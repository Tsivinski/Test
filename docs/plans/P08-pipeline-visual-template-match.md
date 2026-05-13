# P08 — Пайплайн: визуальное сравнение с эталоном (layout score)

## Цель

Вычислить **мягкий** сигнал сходства макета загруженного чека с одним или несколькими эталонами того же банка и записать в `evidence` для последующего XAI (P10).

## Текущее состояние

- [`src/verification/pipeline.py`](src/verification/pipeline.py) — оркестрация стадий.
- [`src/verification/pdf_page_raster.py`](src/verification/pdf_page_raster.py) — рендер страницы.
- [`src/verification/perceptual_hash.py`](src/verification/perceptual_hash.py) — Hamming distance для pHash.
- SSIM: возможно нет в зависимостях — добавить `scikit-image` или реализовать упрощённо на numpy (оценить лицензию/размер).

## Когда запускать стадию

Предусловия (использовать **корневое** поле парсера):

1. `parsed.get("bank")` ≠ «Неизвестно» и при необходимости confidence выше порога `TEMPLATE_BANK_MIN_CONF` (конфиг, default 0.5).
2. В БД есть хотя бы один `is_active` шаблон для этого `bank_key`.

Иначе: стадия no-op, в evidence `template_layout_skipped: reason`.

### Флаги и заглушка evidence (аддендум)

- В [`src/core/config.py`](../../src/core/config.py): `ENABLE_REFERENCE_TEMPLATE_LAYOUT` (по умолчанию `False`).
- Пока флаг `False`, ключ `reference_template` в evidence **не** добавляется.
- Если флаг `True` и парсинг успешен: в [`pipeline.run`](../../src/verification/pipeline.py) записывается заглушка `evidence["reference_template"]` с `schema_version: 1`, `skipped: true`, `skip_reason: "templates_not_configured"`, `bank_key: parsed.get("bank")` — до реализации P05/P08.

### Жизненный цикл `unified_png`

Сравнение макета (будущий P08) выполнять **внутри** `try` до `_persist_document`, до `finally`, где файл удаляется.

## Алгоритм v1

Для каждого активного шаблона банка (лимит N=5 по `updated_at` desc, чтобы не взорвать CPU):

1. Загрузить кэшированный PNG эталона страницы 0 (тот же размер, что в P07).
2. Получить PNG текущего документа страницы 0 из уже существующего шага пайплайна (`unified_png` / аналог — найти точное поле в `pipeline.py`).
3. Привести оба изображения к одному `(H, W)`:

   - Сохранение аспекта с letterbox **или** crop center — выбрать одно и задокументировать; для чеков letterbox предпочтительнее (сохраняет поля).

4. Метрики:

   - `phash_dist` → нормализовать в score `s_phash = 1 - min(1, dist/max_dist)`.
   - `ssim` → уже в [0,1].

5. Итог по шаблону: `s_template = w_p * s_phash + w_s * s_ssim` (веса в конфиге).

**Агрегация:** `template_layout_score = max_k s_template_k`.

## Политика «оригинальность»

- **Не** выставлять финальный вердикт «оригинал» только по score.
- Использовать как: снижение веса других рисков / дополнительный флаг `layout_consistent_with_reference` в evidence для модели fusion (если есть).

## Производительность

- Кэш PNG эталонов в `FileStorageService` или in-memory LRU по `template_id`.
- DPI/размер лимитировать; при таймауте (если введён) — пропуск с логом.

### Backlog (перепроверка, см. [00-index](00-index-etalony-i-metadata.md))

- Явные **метрики** длительности стадии, **лимит N** шаблонов на документ, **таймаут (мс)**, **max DPI**; при необходимости — Prometheus.

## Критерии готовности

- На паре «эталон / слегка изменённый чек» score выше, чем для «другой банк / другой макет» (smoke dataset в tests/fixtures).
- Evidence сериализуется в JSON без numpy types.

## Зависимости

- P01, P05. Связь с P10.
