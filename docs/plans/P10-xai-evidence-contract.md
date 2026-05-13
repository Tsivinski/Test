# P10 — XAI и контракт evidence для шаблонов и ROI

## Цель

Сделать результаты P08–P09 **прозрачными** в существующей системе объяснений (вердикты, флаги, UI), не ломая текущие потребители JSON.

## Текущее состояние

- [`src/verification/verdict_explainability.py`](src/verification/verdict_explainability.py) — человекочитаемые объяснения по кодам/флагам.
- [`frontend/src/utils/verdictXaiExplain.ts`](frontend/src/utils/verdictXaiExplain.ts) — зеркало для фронта.
- Evidence в пайплайне собирается в [`pipeline.py`](../../src/verification/pipeline.py) (поля `metadata`, `visual`, … — уточнить актуальные ключи при реализации).

### Частично реализовано (аддендум)

- При `settings.ENABLE_REFERENCE_TEMPLATE_LAYOUT` и успешном парсе в evidence добавляется объект `reference_template` минимум с полями: `schema_version`, `skipped`, `skip_reason`, `bank_key` (заглушка до P08). При выключенном флаге ключ **отсутствует** (обратная совместимость UI).

## Контракт evidence (предложение)

Новый ключ верхнего уровня: `reference_template` (объект):

```json
{
  "skipped": false,
  "skip_reason": null,
  "bank_key": "Т-Банк",
  "template_id": 12,
  "template_display_name": "Т-Банк квитанция v3",
  "layout_score": 0.82,
  "per_template_scores": [{ "id": 10, "score": 0.61 }, { "id": 12, "score": 0.82 }],
  "metrics": { "phash_dist": 8, "ssim": 0.79 },
  "roi": {
    "source_template_id": 12,
    "applied_rois": 4,
    "flags": ["stamp_missing"],
    "hints_used": ["field_hint_amount"]
  }
}
```

Правила:

- Никаких путей к файлам эталонов в user-facing JSON (только id).
- Числа — native JSON float, округление до 4 знаков на границе API.

## Вердикты

- Новые коды в [`verdict_registry`](src/verification/verdict_registry.py) только если нужны **отдельные** пользовательские сообщения; иначе использовать `evidence.flags` без нового вердикта.
- Пример: `REFERENCE_LAYOUT_LOW` — низкий score; severity MEDIUM по умолчанию.

## Фронт

- В карточке документа блок «Эталон»: score + короткое объяснение + ссылка «какой шаблон» (для админа).

## Критерии готовности

- Explainability покрывает новые флаги (`stamp_missing`, `reference_layout_skipped`, …).
- Нет PII эталона в логах (имя файла пользователя эталона — ок, если не содержит ФИО).

## Зависимости

- P08, P09.
