# Документация проекта

Ниже оставлены только рабочие документы, которые нужны для поддержки и развития системы.

## Ключевые документы

- `architecture/CHECK_VERIFICATION.md`  
  Единый pipeline проверки чека: стадии, verdict-коды, ML fusion, quality gate.

- `web_verification.md`  
  Веб-версия: что умеет UI, какие backend endpoints использует, как быстро проверить функционал.

- `architecture/TELEGRAM_BOT_ARCHITECTURE.md`  
  Telegram-бот: режим доступа, команды, путь обработки PDF, интеграция с backend.

- `training/VISION_RECEIPTS.md`  
  Обучение visual-модели, batch-валидация, hardset workflow и CI quality gate.

## Принцип поддержки docs

- Документ должен описывать текущее поведение кода, а не план/идею.
- Для каждого функционального блока — один актуальный источник.
- Устаревшие концептуальные документы удаляются, а не копятся.
