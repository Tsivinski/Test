# P01 — Схема БД и миграции

## Цель

Заложить устойчивую модель данных для (1) глобального справочника допустимых PDF Creator/Producer по банку и (2) эталонных PDF с несколькими шаблонами на банк и разметкой ROI, без привязки к компании.

## Текущее состояние

- Есть модель [`src/models/bank_template.py`](src/models/bank_template.py) (`bank_templates`) — **ключевые слова/ИНН** для детектора банка, не то же самое, что «эталонный PDF чека».
- Файловый слой [`src/utils/bank_templates_manager.py`](src/utils/bank_templates_manager.py): `templates/banks/{bank}/…`, один логический эталон на банк в `templates_info.json` — **не** заменяем в этом плане, см. [P12](P12-legacy-bank-templates-manager.md).
- Метаданные PDF в парсере: жёсткие списки в [`src/parsers/advanced_parser.py`](src/parsers/advanced_parser.py).

## Таблица 1: `bank_pdf_metadata_allowlist`

**Назначение:** строка = одно правило «для банка B поле F считается нормальным, если значение совпадает с pattern».

Колонки (минимум):

- `id` — PK, bigint/int.
- `bank_key` — `String(200)`, not null, индекс. Каноническое имя банка **как в `analysis.bank`** после нормализации (см. P03: нужен явный список допустимых значений или справочник).
- `channel` — enum: `any`, `desktop`, `ios`. Семантика `ios`: правило применяется только если сработала эвристика «документ с iOS/Quartz» (см. P03).
- `field` — enum: `producer`, `creator`, `both` (оба должны совпасть — редко; опционально в v2), `producer_or_creator` (достаточно одного совпадения — удобно для длинных строк, разбитых между полями).
- `match_kind` — enum: `substring`, `regex`.
- `pattern` — `Text`, not null. Для `regex` — валидный паттерн Python `re`; хранить как UTF-8; лимит длины (например 2000) на уровне приложения.
- `priority` — int, default 0; чем выше, тем раньше проверяется (или наоборот — зафиксировать в коде и в комментарии к миграции).
- `enabled` — bool, default true, индекс составной `(bank_key, enabled)`.
- `comment` — `Text`, nullable.
- `created_at`, `updated_at` — timezone-aware timestamps.
- `updated_by_user_id` — FK `users.id`, nullable для системного сида.

Индексы:

- `(bank_key, enabled, channel)` — выборка правил при парсинге.
- Опционально GIN не нужен при объёме <10k строк.

Ограничения:

- CHECK: `match_kind` допустимые значения.
- Для `regex`: валидация при записи через API (не в БД).

## Таблица 2: `reference_receipt_templates`

**Назначение:** один загруженный PDF — один «эталонный» шаблон; у банка много строк.

- `id` — PK.
- `bank_key` — String, not null, индекс (тот же канон, что allowlist).
- `display_name` — String(300), not null — для поиска в UI.
- `slug` — optional unique per bank `(bank_key, slug)` — для стабильных URL.
- `storage_key` или `relative_path` — String, not null — ключ внутри `FileStorageService` root (см. P05); не хранить абсолютные пути прод-сервера в БД как единственный источник.
- `file_sha256` — String(64), not null — дедуп и инвалидация кэша рендера.
- `page_count` — int, not null default 1.
- `is_active` — bool, default true.
- `notes` — Text.
- `roi_version` — int, default 1 — инкремент при массовом изменении ROI (опционально).
- `created_at`, `updated_at`, `created_by_user_id`.

Индексы:

- `(bank_key, is_active)`.
- Full-text по `display_name` — опционально (SQLite vs Postgres: в проекте уточнить движок; если SQLite — LIKE + lower достаточно для MVP).

## Таблица 3: `reference_template_rois` (или JSONB в шаблоне)

**Два варианта:**

- **A. Отдельная таблица** (предпочтительно для аудита и частичных UPDATE): `id`, `template_id` FK, `page_index` (0-based), `x0,y0,x1,y1` float CHECK 0..1, `roi_type` enum, `label` String nullable, `meta_json` JSON nullable (пороги, цвет), `created_at`, `updated_at`.
- **B. JSONB массив в `reference_receipt_templates`** — меньше JOIN, сложнее diff в аудите.

Рекомендация: **A** для продакшена.

Типы `roi_type` (расширяемый enum в коде + миграция при добавлении):

- `model_attention`
- `stamp_required`
- `field_hint_amount`
- `field_hint_issuer`
- `field_hint_status`
- `custom` — произвольный `meta_json.role`

## Таблица 4 (опционально): `bank_pdf_metadata_allowlist_audit`

Если не использовать общий audit-механизм проекта:

- `id`, `rule_id` FK nullable (после delete хранить snapshot), `action` enum insert/update/delete, `payload_json`, `user_id`, `created_at`.

Иначе: полагаться на `updated_at` / лог приложения — зафиксировать решение в P02.

## Миграции

- Один ревизионный файл Alembic (или принятый в проекте способ) с `upgrade`/`downgrade`.
- **Не** сидить большие данные в той же миграции, если политика репозитория запрещает — сид вынести в P11 (скрипт или админ-кнопка).

## Критерии готовности P01

- Миграция применяется на чистой БД и на существующей без потери данных.
- Все FK и enum согласованы с моделями SQLAlchemy в `src/models/`.
- Документировано сопоставление `bank_key` с полем `analysis.bank` (ссылка на P03).

## Зависимости

- Нет (первый шаг). Блокирует P02, P05.
