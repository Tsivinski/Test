# Аддендум: корректность проверки чека (зафиксировано в коде)

Детальное обоснование см. в плане Cursor «Аддендум планов проверки» (не редактируется в рамках задачи). Здесь — краткая выжимка и чеклист регрессий.

## Что сделано в репозитории

| Тема | Где |
|------|-----|
| Финальный банк до `_analyze_security` | `src/parsers/advanced_parser.py` — `_resolve_bank_key`, порядок в `extract_all_data` |
| Allowlist без БД в парсере | `src/verification/pipeline.py` + `src/services/pdf_metadata_allowlist_cache.py` |
| ML: `has_bank` без смены семантики; новые фичи | `bank_resolved_has`, `bank_allowlist_matched`; `risk_score` из `security_data` |
| Флаги эталона / ROI heatmap | `src/core/config.py` — `ENABLE_REFERENCE_TEMPLATE_LAYOUT`, `ENABLE_ROI_HEATMAP_FUSION` |
| Заглушка `evidence.reference_template` | `src/verification/pipeline.py` при включённом флаге эталона |
| ROI fusion API (выкл. по умолчанию) | `src/verification/heatmap_semantic.py` |
| Тесты порядка / allowlist | `tests/test_parser_bank_security_order.py` |

## Чеклист регрессий перед релизом фич эталонов

- [ ] Документ без эталонов и с пустым кэшем allowlist: те же вердикты метаданных, что до изменений (golden PDF в CI).
- [ ] `ENABLE_REFERENCE_TEMPLATE_LAYOUT=false`: в `evidence` нет ключа `reference_template`.
- [ ] `ENABLE_REFERENCE_TEMPLATE_LAYOUT=true`: есть `reference_template.schema_version`, `skipped`, `bank_key`.
- [ ] `ENABLE_ROI_HEATMAP_FUSION=false`: `tests/test_heatmap_semantic.py` без изменений фикстур — зелёный.
- [ ] Reprocess после загрузки правил в кэш: новые правила подхватываются (после реализации CRUD — вызов `replace_pdf_metadata_allowlist_rules`).

## Остатки после перепроверки (включены в [00-index](00-index-etalony-i-metadata.md))

- Пустой `producer` + allowlist по `creator` (v2) — запланировано в дорожной карте, в коде пока нет.
- Метрики/лимиты/таймаут для P08 — запланировано в P08.
- Новые ключи в `stats` heatmap при сравнении с эталонными JSON — учесть в тестах.
- Вызовы `extract_all_data` без пайплайна — без allowlist до отдельного решения.

## Связанные планы

Обновлены: [P02](P02-api-bank-pdf-metadata-allowlist.md), [P03](P03-parser-security-allowlist.md), [P08](P08-pipeline-visual-template-match.md), [P09](P09-pipeline-roi-stamp-and-heatmap.md), [P10](P10-xai-evidence-contract.md), [00-index](00-index-etalony-i-metadata.md).
