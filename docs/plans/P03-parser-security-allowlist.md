# P03 — Интеграция allowlist в `AdvancedCheckParser._analyze_security`

## Цель

При проверке метаданных PDF учитывать **глобальные админские** правила по банку так, чтобы легитимные сочетания (JasperReports + iText для Сбера, Quartz на iOS, Microsoft Word для отдельных банков) не получали `suspicious_producer` и не попадали в ложные срабатывания логики «producer другого банка».

## Текущее состояние

Файл [`src/parsers/advanced_parser.py`](src/parsers/advanced_parser.py), метод `_analyze_security`:

1. Пустой `producer` → флаги/metadata risk.
2. `trusted_producers` — substring по `producer`.
3. Иначе blacklist `suspicious_producers`.
4. Иначе проверка `producer_map`: если в `producer` есть маркер **другого** банка → подозрительно.

**Creator** почти не участвует в whitelist/blacklist для подозрительности (кроме косвенных путей).

**Проблема:** `Microsoft Word` в `suspicious_producers`, но в вашей таблице у «Ренессанс Кредит» Creator/Producer = Word — нужен **bank-specific allowlist раньше** blacklist.

## Эвристика канала `ios`

Надёжный признак без отдельного поля в БД правил:

- В `metadata.creator` или `metadata.producer` (нормализованный lower) встречается подстрока `quartz pdfcontext` **или** `ios version` + `build`.

Если `channel=ios` у правила — применять только при `is_ios_metadata=True`.

Правила с `channel=any` применяются всегда.

Правила с `channel=desktop` — когда `not is_ios_metadata`.

Уточнение при реализации: некоторые банки пишут iOS только в одном поле — протестировать на реальных PDF.

## Порядок оценки (финальный алгоритм)

Для каждого из полей, участвующих в решении (минимум `producer`, опционально `creator`):

1. **Пустой producer** — сохранить текущую семантику `empty_producer` / `suspicious_metadata` (или ослабить отдельным тикетом; в этом плане — без изменения политики пустоты, если не согласовано).

2. **Bank allowlist hit:** правила из `parser_context["pdf_metadata_allowlist"]` (или кэша через пайплайн) для **`bank_key` = финальный банк** (эмитент > текст > визуал > имя файла), см. [`_resolve_bank_key` / порядок в `extract_all_data`](../../src/parsers/advanced_parser.py).

   - Для каждого правила проверить `channel`, `field`, `match_kind` против соответствующей строки метаданных.
   - При первом совпадении: установить внутренний флаг `bank_allowlist_match=True` и **пропустить** шаги 4–5 для **подозрительности producer** (не пропускать проверку дат created/modified и прочие red flags).

3. **Global `trusted_producers`** — как сейчас (если не было bank hit — можно short-circuit; если был hit — дублирование не вредно).

4. **Blacklist** — только если нет `bank_allowlist_match` для соответствующего поля.

5. **`producer_map` mismatch** — если producer содержит маркер банка X, а **финальный** `bank_key` = Y:

   - Если сработал **bank allowlist** (`bank_allowlist_matched`) — шаги blacklist и cross-bank mismatch для producer **пропускаются** (см. реализацию).
   - Иначе — прежняя логика `producer_map` с `bank_lower` от **финального** банка.

## Порядок вызова (зафиксировано в коде)

В [`extract_all_data`](../../src/parsers/advanced_parser.py): после `structure_data` вычисляются `issuer_bank`, `text_bank`, визуальный банк → **`_resolve_bank_key`** → затем **`_analyze_security(..., bank_key=..., pdf_metadata_allowlist=...)`** → затем **`_extract_ml_features`** (чтобы `risk_score`/`red_flags` брались из переданного `security_data`).

- **`has_bank`** в ML-фичах по-прежнему от `text_data["analysis"]["bank"]` (полный текст), семантика не менялась.
- Добавлены признаки: `bank_resolved_has`, `bank_allowlist_matched` (0/1).
- В `security_data`: поле `bank_allowlist_matched: bool`.
- Blacklist «подозрительных» строк проверяется и по **creator**, и по **producer** (если allowlist не снял флаги).

## Изменения в `ml_features`

Добавлены `bank_resolved_has`, `bank_allowlist_matched`; `risk_score`/`red_flags_count` заполняются из переданного `security_data` (раньше в `text_data` security не лежал — исправлено для консистентности).

## Тесты (минимум)

- Сбер: producer содержит `iText` + creator `JasperReports` — с правилами из сида не должно быть `suspicious_producer`.
- Ренессанс: Word в producer/creator — с правилом по банку не в blacklist.
- Чужой банк с тем же Word — без правила остаётся подозрительным.
- iOS: правило с `channel=ios` не срабатывает на desktop PDF и наоборот.

## Критерии готовности

- Юнит-тесты на `_analyze_security` с поддельным `metadata` и `text_data`.
- Регрессия: существующие документы без правил в БД ведут себя как раньше (пустой кэш = ноль bank rules).

## Зависимости

- P02 (кэш + данные). Разблокирует P11 (часть тестов).

## Backlog (из перепроверки, см. [00-index § Запланировать](00-index-etalony-i-metadata.md))

- **v2:** пустой `producer` + успешный allowlist по `creator` (iOS) — не повышать `suspicious_metadata` только из-за пустого producer (осторожно с детекцией подделок).
