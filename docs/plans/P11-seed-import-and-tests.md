# P11 — Сид из Markdown, импорт CSV, регрессионные тесты

## Цель

Быстро наполнить `bank_pdf_metadata_allowlist` данными из [`docs/bank_check_pdf_metadata.md`](docs/bank_check_pdf_metadata.md) и зафиксировать критические кейсы тестами.

## Сид

### Варианты

1. **Скрипт** `scripts/seed_bank_pdf_metadata_from_md.py` — парсит GFM-таблицу, генерирует SQL или вызывает API.
2. **Alembic data migration** — менее гибко при правках markdown.

Рекомендация: скрипт + документация в README раздела админа.

### Маппинг колонок markdown → правила

Исходные колонки: банк, Creator (чек), Producer (чек), iOS Quartz, iOS Creator.

Правила генерации:

- Для непустого Producer (не `-`, не «чека не существует»): создать `field=producer`, `channel=any` или `desktop`, `match_kind=substring`, pattern = trimmed string (или сокращённый substring для длинных вроде JasperReports — обсудить: лучше хранить **полную** строку как в эталоне банка).
- Для iOS колонок: если есть Quartz/iOS Version — отдельное правило `channel=ios`, на `creator` или `producer` в зависимости от того, куда iOS кладёт строку в ваших сэмплах (может потребоваться два правила с `producer_or_creator`).
- Пустые ячейки — пропуск.

Ручная чистка после сида: админ через UI удаляет дубликаты.

## Тесты (pytest)

### Parser / security

- Файл `tests/test_bank_pdf_metadata_allowlist.py`:
  - mock кэша правил с фикстурой in-memory.
  - кейсы: Сбер Jasper+iText; Ренессанс Word; чужой банк с Word → подозрительно.

### Pipeline (опционально интеграционные)

- Минимальный PDF fixture в `tests/fixtures/` + эталон PNG — smoke для P08 (может быть `@pytest.mark.slow`).

## Критерии готовности

- `pytest tests/test_bank_pdf_metadata_allowlist.py` зелёный в CI.
- Скрипт сида идемпотентен или документирован как «очисти таблицу перед повтором».

## Зависимости

- P01–P03 минимум для тестов allowlist; P08–P09 для расширенных тестов по мере готовности.
