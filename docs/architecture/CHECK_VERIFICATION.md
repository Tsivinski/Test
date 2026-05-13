# Единая проверка банковского чека

## Контракт результата

После обработки в `Document.extraction_summary` (JSON) хранится:

- `verdicts` — список **канонических кодов** (`PROOF_EXISTS`, `FAKE_PROOF`, …). Пустой список означает отсутствие нарушений по правилам пайплайна.
- `verdicts_detail` — те же коды с полем `message_ru` для UI.
- `evidence` — вложенный объект по стадиям: `ingest`, `parse`, `visual`, `metadata`, `semantic`, `duplicate`.

`authenticity_status` и `authenticity_score` выводятся из вердиктов функцией `derive_authenticity_from_verdicts` в [`src/verification/verdict_registry.py`](../../src/verification/verdict_registry.py).

### Политика PDF

Полный конвейер верификации рассчитан на **только PDF**. Файлы иных расширений на ingest получают `UNKNOWN_FILE` (в `evidence.ingest.reason`: `verification_requires_pdf`), без OCR-замены парсера. Превью для растров по-прежнему может строиться, если такой файл попал в обработчик.

### `WRONG_BYTES` и подлинность

Код `WRONG_BYTES` отражает аномалии целостности/структуры (и может приходить из разных источников). Он **не** переводит документ в статус «подделка» (`FAKE`): при отсутствии `FAKE_PROOF` и прочих critical-вердиктов итог **`SUSPICIOUS`**.

## Поток

1. Загрузка файла сохраняет `file_hash` и ставит документ в `pending`.
2. Фоновая задача вызывает `run_verification_for_document` → [`CheckVerificationPipeline`](../../src/verification/pipeline.py): ingest → parse (только PDF через `AdvancedCheckParser`) → **единый растр** первой страницы → превью и **перцептивный хеш** с того же файла → visual (эвристики + опционально ML в `evidence.visual.ml_layer` и fusion) → metadata → semantic → дубликаты → fuse.
3. Ручной повтор: `POST /api/v1/ml/process/{document_id}` запускает тот же пайплайн.

В конце прогона в `Document` сохраняются `processing_started_at`, `processing_completed_at` и `processing_time_ms`; в аналитике overview среднее время обработки — среднее `processing_time_ms` (в секундах, одна десятичная) по завершённым документам с ненулевым временем.

## Дубликаты

`PROOF_EXISTS` выставляется, если в той же `company_id` уже есть другой документ:

1. **Точное совпадение** `file_hash` — `evidence.duplicate.match_kind`: `exact`.
2. Иначе, если у текущего документа заполнен `content_phash` (dHash первой страницы, префикс `dh1:`), поиск ближайшего по **расстоянию Хэмминга** среди сохранённых `content_phash` той же компании. Порог задаётся константой `DEFAULT_PHASH_MAX_HAMMING` в [`src/verification/perceptual_hash.py`](../../src/verification/perceptual_hash.py). При срабатывании: `match_kind`: `perceptual`, в evidence указываются `hamming_distance` и `matched_document_id`.

Один и тот же чек, пересохранённый в другой PDF, обычно даёт разный `file_hash`, но близкий перцептивный хеш.

## Визуальный слой

| Источник | Что даёт | Где в коде |
|----------|-----------|------------|
| Единый растр первой страницы | Один PNG по фиксированному DPI для thumbnail, `content_phash`, яркость в `evidence.visual.unified_raster` | [`pdf_page_raster.py`](../../src/verification/pdf_page_raster.py), DPI `VISUAL_PDF_DPI` (по умолчанию 300) |

**Превью в UI и маска тепловой карты:** до полного выравнивания пайплайна JPEG `preview.jpg` (страница PDF через `fitz` с другим масштабом и лимитом стороны) и PNG overlay из explainability (семантика с единого растра, даунскейл до 1024 px) могут слегка расходиться по пиксельной сетке; в `explainability_data` сохраняются `overlay_reference_width` / `overlay_reference_height` финальной маски для согласованного aspect-ratio на фронте.

| Парсер PDF | `structure_data` (шрифты, layout), `security_data`, `image_data` | [`collect_visual_verdicts`](../../src/verification/visual_forensics.py) |
| Эвристики | Пороги числа шрифтов и `layout_complexity` → подтипы `FAKE_PROOF_*`; яркость с растра — только в `visual_notes` | [`visual_config.py`](../../src/verification/visual_config.py): `VISUAL_FONT_COUNT_THRESHOLD`, `VISUAL_LAYOUT_COMPLEXITY_THRESHOLD`, `VISUAL_RASTER_BRIGHTNESS_THRESHOLD` |
| ML | `evidence.visual.ml_layer`: `fake_risk`, `authenticity_score`, `infer_ms`, `backend`, `elevated_risk` | [`visual_ml.py`](../../src/verification/visual_ml.py) |

### Политика FAKE и ML

- Эвристики по структуре/безопасности по-прежнему маппятся на `FAKE_PROOF` и подтипы; `WRONG_BYTES` из структуры **не** означает подделку в производном статусе (см. выше).
- **Torch** (`.pth` / `.pt`): загрузка [`HybridVisionModel`](../../src/ml/vision/vision_model.py) через `load_from_checkpoint`; вход — тот же препроцесс, что в обучении (`preprocess_image` 512×512 с единого растра).
- **ONNX** (`.onnx`): один входной тензор формы как у torch; первый выход — скаляр «authenticity» в [0,1] или логит (применяется сигмоида).
- **Слияние** [`apply_visual_ml_fusion`](../../src/verification/visual_ml.py): если `fake_risk ≥ VISUAL_ML_FAKE_ALIGN_THRESHOLD` (по умолчанию 0.75) и уже есть визуальный подтип (`FAKE_PROOF_MODIFIED`, `FAKE_PROOF_FONTS_NOT_MATCH`, `FAKE_PROOF_WRONG_LOGO_POSITION`), в вердикты добавляется `FAKE_PROOF`. Если `fake_risk ≥ VISUAL_ML_STANDALONE_ELEVATED_THRESHOLD` (0.92) без таких эвристик — только флаг `ml_layer.elevated_risk`, **без** нового кода вердикта.
- **Dual-threshold контур ML**:
  - `VISUAL_ML_HIGH_RISK_FAKE_MIN` (`T_fake`): при очень высоком `fake_risk` и support-сигнале добавляется `FAKE_PROOF`.
  - `VISUAL_ML_HIGH_RISK_SUSPICIOUS_MIN` (`T_suspicious`): при высоком риске, но без fake-эскалации, добавляется `ML_HIGH_FAKE_RISK`.
  - Guard (`VISUAL_ML_HIGH_RISK_REQUIRES_WEAK_SIGNAL`) ограничивает ML-эскалацию при отсутствии слабых подтверждений.
- **Legacy**: `VISUAL_ML_STANDALONE_FAKE_MIN` остаётся fallback для обратной совместимости.
- Сбой инференса: `ml_layer.error`, остальные стадии не откатываются.

Переменные окружения: `VISUAL_ML_MODEL_PATH`, `VISUAL_ML_MODEL_VERSION`, `VISUAL_ML_FAKE_ALIGN_THRESHOLD`, `VISUAL_ML_STANDALONE_ELEVATED_THRESHOLD`, `VISUAL_ML_HIGH_RISK_FAKE_MIN`, `VISUAL_ML_HIGH_RISK_SUSPICIOUS_MIN`, `VISUAL_ML_HIGH_RISK_REQUIRES_WEAK_SIGNAL`, `VISUAL_ML_STANDALONE_FAKE_MIN`, `VISUAL_ML_THRESHOLD_DRIFT_WARN_DELTA`, `VISUAL_PDF_DPI`.

### Quality gate и active learning

- Batch-скрипт [`scripts/batch_verify_receipt_folders.py`](../../scripts/batch_verify_receipt_folders.py) поддерживает стоп-критерии по новому профилю (`--require-recall-fake-strict-min`, `--require-miss-fake-as-authentic-max`, `--require-fp-original-non-authentic-rate-max`) и завершает работу с `exit code 3` при провале.
- Для цикла дообучения можно сохранять пропущенные фейки через `--active-learning-out` (JSONL pool).
- Автоматический nightly/ручной gate описан в workflow [`strict-quality-gate.yml`](../../.github/workflows/strict-quality-gate.yml).

**Обучение весов на папках оригинал/фейк:** [`docs/training/VISION_RECEIPTS.md`](../training/VISION_RECEIPTS.md).

## Расширение

Новые правила добавляйте в стадии пайплайна и в `VerdictCode` / `VERDICT_MESSAGES_RU`; избегайте произвольных строк в `verdicts`.

## PostgreSQL / миграции

Для существующих БД добавьте при необходимости:

- `documents.thumbnail_path` (TEXT, nullable)
- `documents.content_phash` (VARCHAR(40), nullable, индекс по желанию)

Для локального SQLite недостающие колонки подмешиваются в [`src/db/init_schema.py`](../../src/db/init_schema.py) при старте.
