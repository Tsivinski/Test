"""
Document handler for Telegram bot.
"""
import asyncio
from typing import Optional

from telegram import Update
from telegram.ext import CallbackContext

from src.monitoring.logging import get_logger
from src.bot.handlers.base_handler import BaseHandler
from src.bot.services.document_service import DocumentService
from src.bot.services.ml_service import MLService

logger = get_logger(__name__)


class DocumentHandler(BaseHandler):
    """Handler for document processing."""
    
    def __init__(self):
        super().__init__()
        self.document_service = DocumentService()
        self.ml_service = MLService()
    
    async def handle(self, update: Update, context: CallbackContext) -> None:
        """Handle document upload."""
        try:
            user_context = self.get_user_context(update)
            self.log_user_action(update, "document_upload", **user_context)
            
            # Check if user is registered
            user = await self.user_service.get_user_by_telegram_id(user_context['user_id'])
            if not user:
                await update.message.reply_text(
                    "❌ Вы не зарегистрированы в системе.\n"
                    "Используйте команду /register для регистрации."
                )
                return
            
            # Get document
            document = update.message.document
            if not document:
                await update.message.reply_text("❌ Не удалось получить документ.")
                return
            
            # Check file type
            if not document.file_name.lower().endswith('.pdf'):
                await update.message.reply_text(
                    "❌ Поддерживаются только PDF файлы.\n"
                    "Пожалуйста, отправьте PDF документ."
                )
                return
            
            # Check file size (limit to 20MB)
            if document.file_size > 20 * 1024 * 1024:
                await update.message.reply_text(
                    "❌ Файл слишком большой.\n"
                    "Максимальный размер: 20MB"
                )
                return
            
            # Send processing message
            processing_msg = await update.message.reply_text(
                "🔄 Обрабатываю документ...\n"
                "Это может занять несколько секунд."
            )
            
            # Download document
            file = await context.bot.get_file(document.file_id)
            file_path = await self.document_service.download_document(file, document.file_name)
            
            try:
                # Process document
                result = await self.process_document(file_path, user['id'])
                
                # Update processing message with results
                await processing_msg.edit_text(
                    f"✅ <b>Анализ завершен!</b>\n\n"
                    f"<b>Банк:</b> {result.get('bank', 'Неизвестно')}\n"
                    f"<b>Подлинность:</b> {'✅ Подлинный' if result.get('authenticity') else '❌ Поддельный'}\n"
                    f"<b>Уверенность:</b> {result.get('confidence', 0):.1f}%\n\n"
                    f"Результат сохранен в вашу таблицу Google Sheets.",
                    parse_mode='HTML'
                )
                
                self.track_metrics("document_processing", "success")
                
            except Exception as e:
                await processing_msg.edit_text(
                    f"❌ Ошибка при обработке документа:\n{str(e)}"
                )
                self.track_metrics("document_processing", "error")
                logger.error(f"Document processing error: {e}")
            
            finally:
                # Clean up downloaded file
                await self.document_service.cleanup_file(file_path)
                
        except Exception as e:
            self.logger.error(f"Error in document handler: {e}")
            await self.send_error_message(update, context, "Не удалось обработать документ")
            self.track_metrics("document_upload", "error")
    
    async def process_document(self, file_path: str, user_id: int) -> dict:
        """Process document with ML model."""
        try:
            # Extract features from document
            features = await self.document_service.extract_features(file_path)
            
            # Make ML prediction
            prediction = await self.ml_service.predict_authenticity(features)
            
            # Save check to database
            check_data = {
                'user_id': user_id,
                'file_path': file_path,
                'authenticity': prediction.get('authenticity', False),
                'confidence': prediction.get('confidence', 0.0),
                'bank': prediction.get('bank', 'Unknown'),
                'features': features
            }
            
            check_id = await self.document_service.save_check(check_data)
            
            # Upload to Google Sheets
            await self.document_service.upload_to_sheets(check_data)
            
            return {
                'authenticity': prediction.get('authenticity', False),
                'confidence': prediction.get('confidence', 0.0),
                'bank': prediction.get('bank', 'Unknown'),
                'check_id': check_id
            }
            
        except Exception as e:
            logger.error(f"Document processing failed: {e}")
            raise
    
    async def handle_conversation_state(self, update: Update, context: CallbackContext) -> None:
        """Handle conversation state for registration."""
        try:
            user_context = self.get_user_context(update)
            state = context.user_data.get('state')
            
            if state == 'waiting_company_name':
                company_name = update.message.text
                
                if not company_name or len(company_name.strip()) < 2:
                    await update.message.reply_text(
                        "❌ Название компании должно содержать минимум 2 символа.\n"
                        "Пожалуйста, введите корректное название компании:"
                    )
                    return
                
                # Create company and user
                company = await self.company_service.create_company(company_name.strip())
                user = await self.user_service.create_user(user_context['user_id'], company['id'])
                
                # Clear conversation state
                context.user_data['state'] = None
                
                await update.message.reply_text(
                    f"✅ <b>Регистрация завершена!</b>\n\n"
                    f"<b>Компания:</b> {company_name}\n"
                    f"<b>Пользователь:</b> {user_context.get('first_name', 'Пользователь')}\n\n"
                    f"Теперь вы можете отправлять PDF чеки для анализа!",
                    parse_mode='HTML'
                )
                
                self.log_user_action(update, "registration_completed", company_name=company_name)
                self.track_metrics("user_registration", "success")
                
        except Exception as e:
            self.logger.error(f"Error in conversation state handler: {e}")
            await self.send_error_message(update, context, "Не удалось завершить регистрацию")
            self.track_metrics("user_registration", "error")
