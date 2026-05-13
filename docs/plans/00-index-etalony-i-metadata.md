# Каталог планов: эталонные квитанции и справочник PDF-метаданных

Общий контекст: глобальные правила (без per-company), админы платформы; основной путь проверки — `CheckVerificationPipeline` + `AdvancedCheckParser`; эталоны визуально не должны сливаться с forensic PDF в один скаляр.

**Корректность проверки (аддендум, реализация + чеклист):** [00a-korrektnost-proverki.md](00a-korrektnost-proverki.md)

## Статус: база аддендума уже в коде

Следующее **уже реализовано** и не ждёт P01/P02 — служит фундаментом для остальных эпиков:

- Финальный банк (`_resolve_bank_key`) **до** `_analyze_security`; allowlist по `bank_key` совпадает с `parsed["bank"]`.
- Инъекция allowlist через `parser_context` в [`CheckVerificationPipeline`](../../src/verification/pipeline.py), кэш [`pdf_metadata_allowlist_cache`](../../src/services/pdf_metadata_allowlist_cache.py), парсер **без** обращения к БД.
- ML: `has_bank` без смены семантики; новые признаки `bank_resolved_has`, `bank_allowlist_matched`; `risk_score`/`red_flags` в фичах из актуального `security_data`.
- Флаги `ENABLE_REFERENCE_TEMPLATE_LAYOUT`, `ENABLE_ROI_HEATMAP_FUSION`; заглушка `evidence.reference_template` при включённом флаге; API fusion в `build_semantic_saliency_map` (по умолчанию выкл.).
- Тесты: `tests/test_parser_bank_security_order.py`, регрессия heatmap — зелёные.

Подробности и чеклист регрессий: [00a-korrektnost-proverki.md](00a-korrektnost-proverki.md).

## Запланировать в реализации (выводы перепроверки)

Эти пункты **включить в дорожную карту** при дальнейшей разработке (раньше были только в обсуждении):

| Приоритет | Что сделать | Куда в эпиках |
|-----------|-------------|----------------|
| Средний | **Пустой `producer`, но легитимный `creator` (iOS / Quartz):** опциональная политика v2 — не помечать `suspicious_metadata` только из‑за пустого producer, если для финального банка сработал allowlist по `field=creator`. Сейчас ветка пустого producer allowlist не учитывает. | [P03](P03-parser-security-allowlist.md) + при необходимости правила в [P01](P01-db-schema-migrations.md) |
| Средний | **Метрики и бюджет P08:** лимит числа шаблонов N, таймаут стадии (мс), max DPI, учёт длительности в логах/Prometheus. | [P08](P08-pipeline-visual-template-match.md) |
| Низкий | **Словарь `stats` у heatmap:** при `ENABLE_ROI_HEATMAP_FUSION=false` добавляется `roi_fusion_applied` и т.д.; при сравнении эталонных JSON тестов учитывать новые ключи (на `sal` при выключенном fusion поведение прежнее). | [P09](P09-pipeline-roi-stamp-and-heatmap.md), тесты |
| Низкий | **Вызовы `extract_all_data` вне пайплайна** (ML-скрипты, `BankTemplatesManager`, …): сейчас без `parser_context` — allowlist пустой. После CRUD: либо общий хелпер «parse с кэшем», либо явно документировать, что allowlist только в API-проверке. | [P02](P02-api-bank-pdf-metadata-allowlist.md), [P11](P11-seed-import-and-tests.md) |
| Косметика | Опечатка в комментарии `config` (`adendum` → `addendum`) — **исправлено** в `src/core/config.py`. | — |

## Порядок внедрения и зависимости

```mermaid
flowchart TD
  P01[P01 DB схемы]
  P02[P02 API allowlist]
  P03[P03 Парсер security]
  P04[P04 UI PDF-метаданные]
  P05[P05 API эталонов + файлы]
  P06[P06 UI библиотека эталонов]
  P07[P07 ROI редактор]
  P08[P08 Пайплайн визуальное сравнение]
  P09[P09 Пайплайн ROI и печати]
  P10[P10 XAI и evidence]
  P11[P11 Сид и тесты]
  P12[P12 Legacy консолидация опционально]

  P01 --> P02
  P02 --> P03
  P02 --> P04
  P01 --> P05
  P05 --> P06
  P05 --> P07
  P06 --> P07
  P05 --> P08
  P07 --> P09
  P08 --> P10
  P09 --> P10
  P03 --> P11
  P10 --> P11
  P05 -.-> P12
```

Рекомендуемые **вертикальные срезы** (MVP по ценности):

0. **Уже есть (фундамент):** порядок банка/security, кэш allowlist, флаги, заглушка `reference_template`, API ROI-fusion в heatmap (см. раздел «Статус» выше).
1. **Метаданные end-to-end:** P01 → P02 → P03 → P04 → P11 (часть тестов на allowlist; учесть строку таблицы про пустой producer / v2).
2. **Каталог эталонов без сравнения:** P01 → P05 → P06 (загрузка, поиск, папки по банку).
3. **Разметка:** P07 (после P05–P06).
4. **Проверка как сигнал:** P08 → P09 → P10 → P11.

## Список файлов планов

| Файл | Содержание |
|------|------------|
| [00a-korrektnost-proverki.md](00a-korrektnost-proverki.md) | Аддендум: порядок банка/security, кэш allowlist, флаги, чеклист регрессий |
| [P01-db-schema-migrations.md](P01-db-schema-migrations.md) | Таблицы, индексы, ограничения, миграции Alembic/SQL |
| [P02-api-bank-pdf-metadata-allowlist.md](P02-api-bank-pdf-metadata-allowlist.md) | CRUD, кэш, RBAC, контракты JSON |
| [P03-parser-security-allowlist.md](P03-parser-security-allowlist.md) | Порядок правил, Creator/Producer/iOS, коллизии |
| [P04-frontend-admin-pdf-metadata.md](P04-frontend-admin-pdf-metadata.md) | Страница таблицы, UX, связь с API |
| [P05-api-reference-receipt-templates.md](P05-api-reference-receipt-templates.md) | Шаблоны PDF, хранилище, версии |
| [P06-frontend-reference-receipts-library.md](P06-frontend-reference-receipts-library.md) | «Эталонные квитанции», поиск, дерево банков |
| [P07-roi-editor-and-coordinates.md](P07-roi-editor-and-coordinates.md) | Нормализация координат, типы зон, DocumentViewer |
| [P08-pipeline-visual-template-match.md](P08-pipeline-visual-template-match.md) | phash/SSIM, пороги, multi-template max |
| [P09-pipeline-roi-stamp-and-heatmap.md](P09-pipeline-roi-stamp-and-heatmap.md) | Fusion с heatmap_semantic, stamp_required |
| [P10-xai-evidence-contract.md](P10-xai-evidence-contract.md) | Поля evidence, explainability, флаги |
| [P11-seed-import-and-tests.md](P11-seed-import-and-tests.md) | Импорт из markdown, pytest, регрессии |
| [P12-legacy-bank-templates-manager.md](P12-legacy-bank-templates-manager.md) | Сосуществование с `BankTemplatesManager` |

Корневой план Cursor (исторический): `~/.cursor/plans/эталоны_и_producer-справочник_9345bda8.plan.md` — после разбиения служит оглавлением; тело можно не дублировать.
