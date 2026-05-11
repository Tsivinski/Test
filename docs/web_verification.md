# Проверка веб-интерфейса и данных

Документ сопоставляет экраны CRA с API, фиксирует известные ограничения кода и связывает их с автотестами (`tests/test_web_flow_api.py`, `tests/test_health.py`).

## Подготовка окружения для ручной проверки

| Параметр | Значение |
|----------|----------|
| API | `http://127.0.0.1:8000` (uvicorn), в dev доступен `/docs` |
| Фронт | `http://localhost:3000`, `REACT_APP_API_URL=/api/v1`, proxy на :8000 |
| Роли | Отдельные сессии: обычный пользователь и `admin` |
| Данные | Несколько PDF с разными `status` / `extracted_bank` (загрузка через UI или сиды БД) |

## Матрица: экран → действие → endpoint → автопроверка

| Зона | Действие | Метод и путь | Ручная проверка (Network) | Pytest |
|------|----------|--------------|---------------------------|--------|
| Login | Войти | `POST /api/v1/auth/login` | 200, токены, редирект | `test_login_success_after_register` |
| Register | Регистрация | `POST /api/v1/auth/register` | 201 или 400 дубликат | `test_register_returns_tokens` |
| Forgot password | Отправка формы | зависит от бэкенда | Запрос уходит | нет |
| Dashboard | Загрузка панели | `GET /api/v1/documents?page_size=1000` | Счётчики vs ответ | нет (см. лимит 1000) |
| Documents / список | Список + пагинация | `GET /api/v1/documents` | `items`, `total` | `test_documents_list_contains_seed` |
| Documents | Поиск по банку (`q`) | тот же + `bank_name` в query | Фильтр совпадает | нет |
| Documents | Удалить | `DELETE /api/v1/documents/{id}` | 204/200, список обновлён | нет |
| Documents | Экспорт CSV | `GET /api/v1/export/documents/csv` | Файл, строки | `test_export_csv_download` |
| Documents | Экспорт JSON | `GET /api/v1/export/documents/json` | Файл | `test_export_json_download` |
| Documents / загрузка | Загрузить PDF | `POST /api/v1/documents/upload` | multipart, 201 | нет (тяжёлая обработка) |
| Document details | Скачать файл | `GET /api/v1/documents/{document_id}/download` | blob | `test_download_document_file` |
| Document details | Обработать снова | `POST /api/v1/ml/process/{id}` | нет в API-тестах | нет |
| Analytics | Обновить | `GET .../analytics/overview`, `trends`, `banks` | 200, тело | `test_analytics_overview_keys_and_mock_processing_time` |
| Analytics | 7/30/90 дней | меняются query `date_from`, `period` | Сверка с БД | частично (структура) |
| Analytics | Свой период | `overview` + `trends` + `banks` с `date_from`/`date_to` | Поля дат в UI, перезагрузка при смене | частично (API `test_analytics_trends_custom_date_range`) |
| Analytics | Экспорт отчёта | — | **Только toast**, нет API | нет |
| Settings | Сохранение вкладок | `GET/PUT /api/v1/settings/*`, companies/me | После F5 данные те же | нет |
| Admin | Пользователи / компании / модели / мониторинг | разные `/api/v1/...` | Только под admin, 403 иначе | нет |
| Header / sidebar | Выход | очистка токенов + `/login` | нет | нет |

## Отчёт: OK / ограничение / дефект (приоритет)

| ID | Тема | Статус | Комментарий |
|----|------|--------|-------------|
| G1 | Аналитика «Свой период» | OK | Поля «С» / «По», `date_from`/`date_to` в overview, trends и banks ([Analytics.tsx](../frontend/src/pages/Analytics.tsx), [analytics/routes.py](../src/api/v1/analytics/routes.py)) |
| G2 | Экспорт сводного отчёта на аналитике | дефект UX | Кнопка вызывает только `toast`, запроса нет |
| G3 | Среднее время обработки на дашборде аналитики | дефект данных | [analytics/routes.py](../src/api/v1/analytics/routes.py): `average_processing_time` = константа `42` |
| G4 | Dashboard: объём выборки | риск | До **1000** документов; метрики неполные при большем объёме |
| G5 | Экспорт списка vs фильтры UI | риск | [export/routes.py](../src/api/v1/export/routes.py): нет `bank_name`; список на экране может не совпасть с файлом |
| G6 | Ручные сценарии | остаётся QA | WebSocket, ML reprocess, Excel export (openpyxl), админские формы, forgot-password |

**Приоритет фиксов (рекомендация):** G3 → G2 → согласование G4/G5 с продуктом.

## Запуск автотестов API (без браузера)

Из корня репозитория:

```bash
source venv/bin/activate
pytest tests/test_web_flow_api.py tests/test_health.py -v --no-cov
```

Флаг `--no-cov` опционален, если не нужен htmlcov.

Покрытие `test_web_flow_api.py`: регистрация, логин (с задержкой против коллизии refresh JWT в одну секунду), список документов, фильтр по банку, экспорт CSV/JSON, скачивание файла, структура аналитики (включая зафиксированный мок `average_processing_time == 42`), кастомный диапазон в `analytics/trends`.

При внедрении проверок исправлены несоответствия ORM в экспорте и скачивании: `ExportService` и `FileResponse` используют `original_filename` / `filename`, `extracted_bank`, `extracted_date`, `extracted_transaction_id` вместо несуществующих `file_name`, `bank_name` и т.д.

## Опционально: E2E в браузере

В проекте нет Playwright/Cypress в зависимостях. При необходимости добавить `@playwright/test` во frontend и сценарии: login → documents → открыть карточку → скачать.
