"""
Main Telegram bot application with modular architecture.
"""
import asyncio
import signal
import sys
from typing import Optional

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler, 
    ConversationHandler, filters, ContextTypes
)

from src.monitoring.logging import get_logger, setup_logging
from src.monitoring.metrics import metrics
from src.bot.handlers import CommandHandler as BotCommandHandler, DocumentHandler, ErrorHandler
from src.config import TELEGRAM_TOKEN, APP_ENV, DEBUG

logger = get_logger(__name__)


class TelegramBot:
    """Main Telegram bot class with modular architecture."""
    
    def __init__(self):
        self.application: Optional[Application] = None
        self.command_handler = BotCommandHandler()
        self.document_handler = DocumentHandler()
        self.error_handler = ErrorHandler()
        
        # Conversation states
        self.REGISTRATION_STATE = 1
        
    async def initialize(self):
        """Initialize the bot application."""
        try:
            # Setup logging
            setup_logging()
            
            # Create application
            self.application = Application.builder().token(TELEGRAM_TOKEN).build()
            
            # Add handlers
            await self.setup_handlers()
            
            # Add error handler
            self.application.add_error_handler(self.error_handler.handle_error)
            
            # Start metrics server
            if APP_ENV == "production":
                metrics.start_server()
            
            logger.info("Bot initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize bot: {e}")
            raise
    
    async def setup_handlers(self):
        """Setup all bot handlers."""
        try:
            # Command handlers
            self.application.add_handler(CommandHandler("start", self.command_handler.handle_start))
            self.application.add_handler(CommandHandler("help", self.command_handler.handle_help))
            self.application.add_handler(CommandHandler("register", self.command_handler.handle_register))
            self.application.add_handler(CommandHandler("my_checks", self.command_handler.handle_my_checks))
            self.application.add_handler(CommandHandler("my_stats", self.command_handler.handle_my_stats))
            self.application.add_handler(CommandHandler("my_dashboard", self.command_handler.handle_my_dashboard))
            
            # Admin command handlers
            self.application.add_handler(CommandHandler("admin_stats", self.command_handler.handle_admin_stats))
            
            # Conversation handler for registration
            registration_handler = ConversationHandler(
                entry_points=[CommandHandler("register", self.command_handler.handle_register)],
                states={
                    self.REGISTRATION_STATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.document_handler.handle_conversation_state)]
                },
                fallbacks=[CommandHandler("cancel", self.cancel_registration)]
            )
            self.application.add_handler(registration_handler)
            
            # Document handler
            self.application.add_handler(MessageHandler(filters.Document.PDF, self.document_handler.handle))
            
            # Text message handler for conversation states
            self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_text_message))
            
            logger.info("Handlers setup completed")
            
        except Exception as e:
            logger.error(f"Failed to setup handlers: {e}")
            raise
    
    async def handle_text_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle text messages."""
        try:
            # Check if user is in conversation state
            state = context.user_data.get('state')
            if state:
                await self.document_handler.handle_conversation_state(update, context)
                return
            
            # Default response for text messages
            await update.message.reply_text(
                "🤖 Я понимаю только команды и PDF файлы.\n\n"
                "Используйте /help для получения списка команд."
            )
            
        except Exception as e:
            logger.error(f"Error handling text message: {e}")
            await self.error_handler.send_user_error_message(update, context, e)
    
    async def cancel_registration(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Cancel registration process."""
        try:
            context.user_data['state'] = None
            await update.message.reply_text(
                "❌ Регистрация отменена.\n"
                "Используйте /register для повторной регистрации."
            )
            return ConversationHandler.END
            
        except Exception as e:
            logger.error(f"Error canceling registration: {e}")
            return ConversationHandler.END
    
    async def start(self):
        """Start the bot."""
        try:
            if not self.application:
                await self.initialize()
            
            logger.info("Starting Telegram bot...")
            
            # Start the bot
            await self.application.initialize()
            await self.application.start()
            await self.application.updater.start_polling()
            
            logger.info("Bot started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start bot: {e}")
            raise
    
    async def stop(self):
        """Stop the bot."""
        try:
            if self.application:
                logger.info("Stopping Telegram bot...")
                await self.application.updater.stop()
                await self.application.stop()
                await self.application.shutdown()
                logger.info("Bot stopped successfully")
                
        except Exception as e:
            logger.error(f"Error stopping bot: {e}")
    
    async def run(self):
        """Run the bot with graceful shutdown."""
        try:
            await self.start()
            
            # Setup signal handlers for graceful shutdown
            def signal_handler(signum, frame):
                logger.info(f"Received signal {signum}, shutting down...")
                asyncio.create_task(self.stop())
                sys.exit(0)
            
            signal.signal(signal.SIGINT, signal_handler)
            signal.signal(signal.SIGTERM, signal_handler)
            
            # Keep the bot running
            while True:
                await asyncio.sleep(1)
                
        except Exception as e:
            logger.error(f"Bot runtime error: {e}")
            raise
        finally:
            await self.stop()


async def main():
    """Main function to run the bot."""
    bot = TelegramBot()
    await bot.run()


if __name__ == "__main__":
    asyncio.run(main())
