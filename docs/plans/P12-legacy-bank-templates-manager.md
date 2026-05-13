# P12 — Сосуществование и консолидация с `BankTemplatesManager`

## Цель

Исключить дублирование истины между файловым `templates/banks/` + `templates_info.json` и новой БД эталонов (P01/P05), а также понять судьбу `template_score` в [`src/ml/formalized_ensemble.py`](src/ml/formalized_ensemble.py).

## Текущее состояние

- [`BankTemplatesManager`](src/utils/bank_templates_manager.py): косинусное сходство **числовых** `features` между текущим чеком и одним сохранённым шаблоном на банк.
- [`CheckVerificationPipeline`](src/verification/pipeline.py): **не** вызывает этот менеджер.
- ML путь может вызывать ensemble — отдельно от основного API-пайплайна.

## Стратегии (выбрать одну при реализации)

### Стратегия «freeze legacy»

- Оставить `BankTemplatesManager` без изменений для старых скриптов обучения.
- Новый продуктовый функционал только через БД эталонов.
- Документировать в README как deprecated.

### Стратегия «адаптер»

- Реализовать `ReferenceTemplateService.get_layout_score()` и внутри для обратной совместимости: если для банка нет БД-эталонов — fallback на legacy файлы (один PDF).

### Стратегия «миграция»

- Одноразовый скрипт: каждый `{bank}_template.pdf` → строка `reference_receipt_templates` + импорт ROI пустой.
- После миграции удалить дубли из json или перестать писать в `templates_info.json`.

## Риски

- Разные метрики сходства (features vs image) дадут разные числа — не смешивать в один threshold без калибровки.

## Критерии готовности

- В коде один понятный entry point для «сравнить с эталоном банка», используемый пайплайном.
- Документ в `docs/` с выбранной стратегией.

## Зависимости

- После стабилизации P05–P09.
