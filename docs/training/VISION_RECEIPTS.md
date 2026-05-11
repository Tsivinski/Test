# Обучение визуальной модели для проверки чеков

Обучение согласовано с прод-пайплайном: первый лист PDF рендерится с **DPI** из `VISUAL_PDF_DPI` (см. [`visual_config`](../../src/verification/visual_config.py)), размер тензора **512×512**, как в [`visual_ml._build_input_tensor`](../../src/verification/visual_ml.py).

## Структура данных

- Каталог **оригинальных** PDF (рекурсивно все `.pdf`).
- Каталог **фейковых** PDF.

Пример (ваши пути):

- `RECEIPT_TRAIN_ORIG_DIR=/Users/nikita/Projects/Чеки/Оригинал`
- `RECEIPT_TRAIN_FAKE_DIR=/Users/nikita/Projects/Чеки/Фейк`

## Запуск

Из корня репозитория, с активированным venv:

```bash
export RECEIPT_TRAIN_ORIG_DIR="/Users/nikita/Projects/Чеки/Оригинал"
export RECEIPT_TRAIN_FAKE_DIR="/Users/nikita/Projects/Чеки/Фейк"
export RECEIPT_TRAIN_OUTPUT="/path/to/receipt_vision.pt"

python -m src.ml.vision.train_vision --epochs 50 --batch-size 16
```

Или явно:

```bash
python -m src.ml.vision.train_vision \
  --original-dir "/Users/nikita/Projects/Чеки/Оригинал" \
  --fake-dir "/Users/nikita/Projects/Чеки/Фейк" \
  --output "/path/to/receipt_vision.pt"
```

Режим **только БД** (старый путь): не передавайте обе папки или укажите `--use-db`.

### Видимый прогресс в терминале / в чате агента

По умолчанию **`--progress-every 1`**: в лог идёт **каждый** train- и val-батч с меткой времени, номером батча, `loss` и длительностью последнего шага — так видно, что процесс не завис (на CPU шаги могут быть долгими).

- Реже строки: `--progress-every 5` (train и val с тем же шагом).
- Классический прогресс-бар: `--tqdm` (построчный лог батчей отключается).

### Стабильность loss (val)

Перед `BCEWithLogitsLoss` по голове **authenticity** логиты ограничиваются **±VISION_TRAIN_LOGIT_CLIP** (по умолчанию **20**), чтобы средний val не «взрывался» из‑за экстремальных logits. Переменная читается только скриптом обучения.

### Усиленное обучение (по умолчанию для папок)

Скрипт [`train_vision.py`](../../src/ml/vision/train_vision.py) дополнительно:

- **Cosine LR + warmup** по эпохам (`VISION_TRAIN_WARMUP_EPOCHS`, по умолчанию 3; нижняя граница множителя — `VISION_TRAIN_COSINE_ETA_MIN`, по умолчанию 0.02).
- **Разный LR** для backbone (EfficientNet + ViT) и голов: backbone умножается на `VISION_TRAIN_BACKBONE_LR_MULT` (по умолчанию 0.12).
- **Label smoothing** по authenticity при `authenticity_only` (`VISION_TRAIN_LABEL_SMOOTHING`, по умолчанию 0.06).
- **Короткая заморозка backbone** в начале для папок (`VISION_TRAIN_FREEZE_BACKBONE_EPOCHS`, по умолчанию 1; для БД — 0).
- **AMP** (mixed precision) на **CUDA** автоматически.
- **`pos_weight` в BCE** включается, если **нет** `WeightedRandomSampler`; при балансировке сэмплера по умолчанию pos_weight выключен (избегаем двойного перекоса). Принудительно: `VISION_TRAIN_USE_POS_WEIGHT=1` / выкл. `0`.
- **Отбор лучшего чекпоинта**: при бинарных метках и `authenticity_only` — по **максимальному F1 класса «фейк»** на val (порог подбирается на сетке 0.25…0.75); иначе — по минимальному val loss. В чекпоинт пишется `best_threshold_fake` (для отчёта на test; прод-инференс по-прежнему использует свои пороги в `visual_ml`).
- **Hardset-дообучение**: можно подключить JSONL-манифест сложных примеров (`--hardset-manifest`, `--hardset-repeat`), собранный из batch-отчёта.

## Подключение к проверке (API / пайплайн)

Переменные читает [`visual_ml.py`](../../src/verification/visual_ml.py) через `os.environ` (удобно прописать в `.env` процесса API/Celery):

```bash
export VISUAL_ML_MODEL_PATH="/Users/nikita/Projects/PDF/artifacts/receipt_vision.pt"
export VISUAL_ML_MODEL_VERSION="1.0"
```

При необходимости подстройте пороги слияния ML с эвристиками: `VISUAL_ML_FAKE_ALIGN_THRESHOLD`, `VISUAL_ML_STANDALONE_ELEVATED_THRESHOLD` (см. [`CHECK_VERIFICATION.md`](../architecture/CHECK_VERIFICATION.md)).
Для aggressive-fake-detection используйте dual-threshold:
- `VISUAL_ML_HIGH_RISK_FAKE_MIN` (`T_fake`) — перевод в `fake` только при support-сигналах.
- `VISUAL_ML_HIGH_RISK_SUSPICIOUS_MIN` (`T_suspicious`) — перевод в `suspicious`.
Чтобы ограничить ложные тревоги от standalone-ML, включён guard: `VISUAL_ML_HIGH_RISK_REQUIRES_WEAK_SIGNAL=1` (по умолчанию).

### Офлайн-валидация качества (quality gate)

Для оценки на папках используйте изолированный прогон (без межфайловых дубликатов):

```bash
AUTHENTICITY_SOLE_UNKNOWN_PRODUCER_AS_AUTHENTIC=1 \
python scripts/batch_verify_receipt_folders.py \
  --original-dir "/Users/nikita/Projects/Чеки/Оригинал" \
  --fake-dir "/Users/nikita/Projects/Чеки/Фейк" \
  --report artifacts/folder_verify_report_isolated.csv \
  --sweep-standalone-threshold \
  --require-fp-original-non-authentic-rate-max 0.05 \
  --require-recall-fake-strict-min 0.40 \
  --require-miss-fake-as-authentic-max 0.60
```

- Скрипт печатает KPI:
  - `FP_original_non_authentic`
  - `Recall_fake_non_authentic` (`fake` + `suspicious`)
  - `Recall_fake_strict` (`fake` only)
  - `Miss_fake_as_authentic`
- При нарушении quality gate завершает процесс с `exit code 3`.
- В отчёт CSV добавляются ML-поля (`ml_fake_risk`, `ml_authenticity_score`, `ml_elevated_risk`, `ml_error`) для калибровки порогов.
- Для анализа сегментов также пишутся `bank`, `metadata_producer`, `security_risk_score`, `security_red_flags_count`, и `ml_high_risk_weak_support`.
- `--sweep-standalone-threshold` подбирает пару (`T_fake`, `T_suspicious`) в рамках заданного FP-ограничения.
- `--active-learning-out` сохраняет JSONL с `fake_missed_as_authentic` для retrain pool.

### Согласование train/runtime порогов

- При `VISUAL_ML_MODEL_PATH=...pt` в evidence пишется `checkpoint_best_threshold_fake`.
- Если задан `VISUAL_ML_STANDALONE_FAKE_MIN` и он сильно отличается от train-порога в чекпоинте, в лог пишется warning.
- Допустимую дельту warning регулирует `VISUAL_ML_THRESHOLD_DRIFT_WARN_DELTA` (по умолчанию `0.15`).

### Hardset workflow (фаза retrain)

```bash
# 1) Собрать hardset из batch-отчёта
python scripts/build_hardset_from_report.py \
  --report artifacts/folder_verify_report_strict_profile.csv \
  --out-dir artifacts/hardset \
  --copy

# 2) Короткий retrain с hardset
python -m src.ml.vision.train_vision \
  --original-dir "/Users/nikita/Projects/Чеки/Оригинал" \
  --fake-dir "/Users/nikita/Projects/Чеки/Фейк" \
  --output artifacts/receipt_vision_hardset.pt \
  --hardset-manifest artifacts/hardset/hardset_manifest.jsonl \
  --hardset-repeat 2
```

### Калибровка policy из отчёта

```bash
python scripts/calibrate_policy_from_report.py \
  --report artifacts/folder_verify_report_deep_plan.csv \
  --fp-original-non-authentic-rate-max 0.05 \
  --require-weak-support-for-fake \
  --out-json artifacts/strict_policy_calibration.json
```

Если `best=null`, это означает: на текущем наборе нет пары порогов, которая удовлетворяет
ограничению по FP и заметно поднимает recall фейков.

## Поведение обучения

- Стратифицированный train/val/test при метках только 0 и 1.
- Баланс классов: `WeightedRandomSampler` на train.
- Для папок по умолчанию **только authenticity loss**; на val при этом **anomaly-голова не считается** (меньше шума в логе).
- Лучший чекпоинт перед test подгружается в **ту же** модель через `load_state_dict` (без повторной инициализации ViT с Hugging Face).
- В лог пишутся precision/recall/F1 для класса «фейк» на test (**@0.5** и при наличии — **@best_threshold_fake** с val).
