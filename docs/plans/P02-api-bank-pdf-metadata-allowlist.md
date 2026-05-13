# P02 — API: справочник PDF-метаданных (allowlist)

## Цель

HTTP API для CRUD правил `bank_pdf_metadata_allowlist` с проверкой прав **только admin**, предсказуемой валидацией и инвалидацией кэша чтения правил.

## Текущее состояние

- Паттерн админ-роутов: [`src/api/v1/admin/models.py`](src/api/v1/admin/models.py), [`src/api/v1/admin/monitoring.py`](src/api/v1/admin/monitoring.py).
- Регистрация в [`src/api/main.py`](src/api/main.py).
- RBAC: [`src/api/dependencies/rbac.py`](src/api/dependencies/rbac.py) или аналог `require_admin`.

## Контракт API (черновик)

Префикс: `/api/v1/admin/bank-pdf-metadata-rules` (название финализировать в одном стиле с остальным API).

### GET `/` (список)

Query:

- `bank_key` — optional filter.
- `enabled` — optional bool.
- `page`, `page_size` — пагинация.

Response: `{ items: [...], total }`.

Элемент:

- все поля сущности кроме внутренних + опционально `updated_by_email` (join) для UI.

### GET `/{id}`

Одна запись или 404.

### POST `/`

Body: `bank_key`, `channel`, `field`, `match_kind`, `pattern`, `priority`, `enabled`, `comment`.

Валидация:

- `pattern` non-empty после trim.
- `match_kind=regex` → компиляция `re.compile(pattern)`; при ошибке 422 с телом ошибки компилятора (без утечки стека в проде).
- `bank_key` ∈ allowlist канонических банков (enum из кода или GET `/banks` helper) — иначе 422, чтобы не копить мусорные ключи.

### PATCH `/{id}`

Частичное обновление; те же валидации.

### DELETE `/{id}`

Hard delete или soft (`enabled=false`) — **решение:** soft-delete опционально; для простоты MVP hard delete + audit row (P01).

### POST `/import` (опционально в P02 или отложить в P11)

- CSV или JSON array; идемпотентность по `(bank_key, channel, field, pattern)` — обсудить (upsert vs skip duplicates).

## Кэш

- Модуль `BankPdfMetadataAllowlistCache` в `src/services/` или `src/verification/`:

  - При старте приложения: lazy load при первом запросе парсера **или** eager в `startup` (предпочтительно lazy + TTL 60s для простоты).
  - При любом успешном POST/PATCH/DELETE: `cache.invalidate_all()` или версионирование `cache_version` int в памяти.

- Альтернатива Redis: только если уже есть инфраструктура; иначе не усложнять.

### Реализовано (аддендум корректности)

- In-process модуль: [`src/services/pdf_metadata_allowlist_cache.py`](../../src/services/pdf_metadata_allowlist_cache.py) — `get_cached_pdf_metadata_allowlist_rules()`, `replace_pdf_metadata_allowlist_rules()`, `invalidate_pdf_metadata_allowlist_cache()`, `set_pdf_metadata_allowlist_rules_for_tests()`.
- [`CheckVerificationPipeline._parse_file`](../../src/verification/pipeline.py) передаёт в парсер `parser_context={"pdf_metadata_allowlist": list(get_cached_pdf_metadata_allowlist_rules())}`. Парсер **не** обращается к БД.
- После появления CRUD API: при успешной мутации вызывать `replace_pdf_metadata_allowlist_rules(...)` или перезагрузку из БД + инвалидация.

## Безопасность

- Только роль `admin` (как в существующих admin routes).
- Rate limit: наследовать глобальный middleware.
- `regex` DoS: ограничить длину pattern; опционально `re.match` с timeout (сложно в CPython) — на практике лимит длины + запрет катастрофических конструкций (опционально v2).

## Критерии готовности

- OpenAPI обновлён, `/docs` показывает схемы.
- Postman/curl примеры в комментарии к PR (не обязательно отдельный файл).
- После CRUD следующий GET списка в парсере видит изменения ≤1 TTL (см. P03).

## Зависимости

- P01. Блокирует P03, P04.
