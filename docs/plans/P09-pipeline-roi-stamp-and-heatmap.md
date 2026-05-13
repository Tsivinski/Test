# P09 — Пайплайн: ROI → салентность, обязательная печать, подсказки полей

## Цель

Использовать разметку P07 при обработке пользовательского чека: усилить внимание модели на зонах, проверить наличие печати в ROI, сузить OCR для извлечения суммы/эмитента.

## Точки интеграции

1. [`src/verification/heatmap_semantic.py`](../../src/verification/heatmap_semantic.py) — функция `build_semantic_saliency_map(..., enable_roi_fusion=..., roi_fusion_boost=...)`. При `enable_roi_fusion=False` или `roi_fusion_boost=None` результат **бит-в-бит** совпадает с прежней логикой (регрессия [`tests/test_heatmap_semantic.py`](../../tests/test_heatmap_semantic.py)).
2. Флаг в [`src/core/config.py`](../../src/core/config.py): `ENABLE_ROI_HEATMAP_FUSION` (по умолчанию `False`). Пайплайн передаёт его в `build_semantic_saliency_map` из [`_build_semantic_overlay_base64`](../../src/verification/pipeline.py).
3. [`src/verification/pipeline.py`](../../src/verification/pipeline.py) — после известен `bank_key` и есть unified размеры — загрузить ROI, спроецировать в координаты текущего растра (см. P07: общая функция проекции).
4. Парсер полей ([`AdvancedCheckParser`](../../src/parsers/advanced_parser.py)) — опционально в v2: если есть `field_hint_amount` ROI, сначала искать сумму внутри bbox текста OCR.

## Типы ROI — поведение

### `model_attention`

- Построить гауссову «каплю» или прямоугольную маску с плавными краями внутри ROI на сетке салентности.
- Объединить с существующей семантической картой: `S = clamp(S + α * M_roi, 0, 1)` или `max(S, α*M)`.

### `stamp_required`

- Heuristic v1: в ROI на бинаризованном изображении считать долю «чернил» (или edge density) > порога `T_stamp`, иначе флаг `stamp_missing` в evidence.
- Не смешивать с пустым текстом OCR (печать может быть без текста).

### `field_hint_*`

- v1: только логирование в evidence «подсказка существует» для отладки.
- v2: ограничить regex суммы текстом OCR, попавшим в bbox (нужны координаты слов — уже есть в пайплайне).

## Выбор эталона для ROI

Если несколько шаблонов:

- Взять эталон с **максимальным** `template_layout_score` из P08 для этого же документа; если P08 пропущен — первый активный по `updated_at` (явно задокументировать fallback).

## Критерии готовности

- Юнит-тест: синтетическое изображение + ROI → ожидаемое изменение heatmap (сумма пикселей маски).
- `stamp_required` на чистом белом ROI → флаг missing.

## Зависимости

- P07 (координаты), P05 (данные), P08 (желательно для выбора эталона). Связь с P10.
