# P05 — API и хранение: эталонные PDF (шаблоны)

## Цель

Хранить **несколько** эталонных PDF на один `bank_key`, отдавать файлы безопасно, связывать с БД и готовить данные для P07–P09.

## Текущее состояние

- [`src/services/file_storage.py`](src/services/file_storage.py) — корень хранилища документов.
- Таблица из P01: `reference_receipt_templates`, `reference_template_rois`.

## Структура файлов на диске

Рекомендуемый layout под root storage:

`reference_receipts/{template_id}/source.pdf`

- `template_id` — из БД (не угадываемый извне для security-through-obscurity недостаточно; см. ниже).
- При загрузке: вычислить `sha256`, сохранить в БД; при совпадении sha для того же банка — опционально предупредить дубликат.

## API (черновик)

Префикс: `/api/v1/admin/reference-receipt-templates`.

### GET `/`

Query: `bank_key`, `q` (поиск по `display_name`), `is_active`, пагинация.

### POST `/` (multipart)

- Поля: `bank_key`, `display_name`, `notes`, файл `file`.
- Лимит размера (например 15 MB) — согласовать с nginx и `FileStorageService`.
- После сохранения: опционально фоновая задача — пререндер первой страницы в PNG для миниатюры (`reference_receipts/{id}/thumb.png`) — ускоряет P06; можно отложить.

### GET `/{id}`

Метаданные + presigned URL или прокси `GET /{id}/file` с `Content-Disposition: inline` для просмотра в браузере (CORS, auth cookie).

### PATCH `/{id}`

`display_name`, `notes`, `is_active`.

### DELETE `/{id}`

Удалить файл с диска и строки ROI (cascade FK) или soft-delete шаблон с пометкой «осиротевшие файлы» — выбрать одно поведение и документировать.

### GET `/{id}/rois`

Список ROI (если не вложены в GET шаблона).

### PUT `/{id}/rois`

Замена всего набора ROI одним запросом (проще для редактора) или CRUD по одному ROI — выбрать; для P07 удобен **PUT bulk** с валидацией bbox.

## Безопасность

- Только `admin`.
- Запрет path traversal: не принимать пользовательские пути, только UUID/int id.
- ClamAV/антивирус — вне скоупа, отметить как future.

## Критерии готовности

- Загрузка PDF → строка в БД → скачивание/просмотр тем же пользователем.
- Каскадное удаление ROI согласовано.

## Зависимости

- P01. Блокирует P06, P07, P08, P09.
