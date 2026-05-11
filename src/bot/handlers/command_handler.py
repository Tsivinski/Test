"""
Command handler for Telegram bot.
"""
from telegram import Update
from telegram.ext import CallbackContext

from src.monitoring.logging import get_logger
from src.bot.handlers.base_handler import BaseHandler

logger = get_logger(__name__)


class CommandHandler(BaseHandler):
    """Handler for bot commands."""
    
    async def handle_start(self, update: Update, context: CallbackContext) -> None:
        """Handle /start command."""
        try:
            user_context = self.get_user_context(update)
            self.log_user_action(update, "start_command", **user_context)
            
            welcome_text = f"""
👋 Добро пожаловать в <b>PDF Check Auth Bot</b>!

Привет, {user_context.get('first_name', 'пользователь')}!

Этот бот поможет вам проверить подлинность банковских чеков с помощью ИИ.

<b>Что умеет бот:</b>
✅ Анализ PDF чеков на подлинность
✅ Определение банка-эмитента
✅ Сохранение результатов в Google Sheets
✅ Статистика и аналитика

<b>Начните с команды /register для регистрации в системе.</b>
"""
            
            await update.message.reply_text(welcome_text, parse_mode='HTML')
            self.track_metrics("start_command", "success")
            
        except Exception as e:
            self.logger.error(f"Error in start command: {e}")
            await self.send_error_message(update, context, "Не удалось обработать команду /start")
            self.track_metrics("start_command", "error")
    
    async def handle_register(self, update: Update, context: CallbackContext) -> None:
        """Handle /register command."""
        try:
            user_context = self.get_user_context(update)
            self.log_user_action(update, "register_command", **user_context)
            
            # Check if user already exists
            user = await self.user_service.get_user_by_telegram_id(user_context['user_id'])
            
            if user:
                await update.message.reply_text(
                    "✅ Вы уже зарегистрированы в системе!\n\n"
                    "Используйте /my_dashboard для доступа к панели управления."
                )
                return
            
            # Start registration process
            await update.message.reply_text(
                "📝 <b>Регистрация в системе</b>\n\n"
                "Для регистрации нам нужна информация о вашей компании.\n\n"
                "Пожалуйста, введите название вашей компании:",
                parse_mode='HTML'
            )
            
            # Set conversation state
            context.user_data['state'] = 'waiting_company_name'
            self.track_metrics("register_command", "success")
            
        except Exception as e:
            self.logger.error(f"Error in register command: {e}")
            await self.send_error_message(update, context, "Не удалось начать регистрацию")
            self.track_metrics("register_command", "error")
    
    async def handle_help(self, update: Update, context: CallbackContext) -> None:
        """Handle /help command."""
        try:
            self.log_user_action(update, "help_command")
            await self.send_help_message(update, context)
            self.track_metrics("help_command", "success")
            
        except Exception as e:
            self.logger.error(f"Error in help command: {e}")
            await self.send_error_message(update, context, "Не удалось показать справку")
            self.track_metrics("help_command", "error")
    
    async def handle_my_checks(self, update: Update, context: CallbackContext) -> None:
        """Handle /my_checks command."""
        try:
            user_context = self.get_user_context(update)
            self.log_user_action(update, "my_checks_command", **user_context)
            
            user = await self.user_service.get_user_by_telegram_id(user_context['user_id'])
            if not user:
                await update.message.reply_text(
                    "❌ Вы не зарегистрированы в системе.\n"
                    "Используйте команду /register для регистрации."
                )
                return
            
            # Get user's checks
            checks = await self.user_service.get_user_checks(user['id'])
            
            if not checks:
                await update.message.reply_text(
                    "📋 У вас пока нет проверенных чеков.\n\n"
                    "Отправьте PDF файл чека для анализа!"
                )
                return
            
            # Format checks list
            checks_text = "📋 <b>Ваши чеки:</b>\n\n"
            for i, check in enumerate(checks[:10], 1):  # Show last 10 checks
                status_emoji = "✅" if check.get('authenticity') else "❌"
                checks_text += f"{i}. {status_emoji} {check.get('issuer_bank', 'Неизвестный банк')}\n"
                checks_text += f"   Дата: {check.get('created_at', 'Неизвестно')}\n\n"
            
            if len(checks) > 10:
                checks_text += f"... и еще {len(checks) - 10} чеков"
            
            await update.message.reply_text(checks_text, parse_mode='HTML')
            self.track_metrics("my_checks_command", "success")
            
        except Exception as e:
            self.logger.error(f"Error in my_checks command: {e}")
            await self.send_error_message(update, context, "Не удалось получить список чеков")
            self.track_metrics("my_checks_command", "error")
    
    async def handle_my_stats(self, update: Update, context: CallbackContext) -> None:
        """Handle /my_stats command."""
        try:
            user_context = self.get_user_context(update)
            self.log_user_action(update, "my_stats_command", **user_context)
            
            user = await self.user_service.get_user_by_telegram_id(user_context['user_id'])
            if not user:
                await update.message.reply_text(
                    "❌ Вы не зарегистрированы в системе.\n"
                    "Используйте команду /register для регистрации."
                )
                return
            
            # Get user statistics
            stats = await self.user_service.get_user_statistics(user['id'])
            
            stats_text = f"""
📊 <b>Ваша статистика</b>

<b>Общее количество чеков:</b> {stats.get('total_checks', 0)}
<b>Подлинные чеки:</b> {stats.get('authentic_checks', 0)}
<b>Поддельные чеки:</b> {stats.get('fake_checks', 0)}
<b>Процент подлинности:</b> {stats.get('authenticity_rate', 0):.1f}%

<b>Топ банки:</b>
"""
            
            for bank, count in stats.get('top_banks', []):
                stats_text += f"• {bank}: {count} чеков\n"
            
            await update.message.reply_text(stats_text, parse_mode='HTML')
            self.track_metrics("my_stats_command", "success")
            
        except Exception as e:
            self.logger.error(f"Error in my_stats command: {e}")
            await self.send_error_message(update, context, "Не удалось получить статистику")
            self.track_metrics("my_stats_command", "error")
    
    async def handle_my_dashboard(self, update: Update, context: CallbackContext) -> None:
        """Handle /my_dashboard command."""
        try:
            user_context = self.get_user_context(update)
            self.log_user_action(update, "my_dashboard_command", **user_context)
            
            user = await self.user_service.get_user_by_telegram_id(user_context['user_id'])
            if not user:
                await update.message.reply_text(
                    "❌ Вы не зарегистрированы в системе.\n"
                    "Используйте команду /register для регистрации."
                )
                return
            
            # Get dashboard data
            dashboard_data = await self.user_service.get_dashboard_data(user['id'])
            
            dashboard_text = f"""
🎛️ <b>Панель управления</b>

<b>Компания:</b> {user.get('company_name', 'Не указана')}
<b>Дата регистрации:</b> {user.get('created_at', 'Неизвестно')}

<b>Быстрые действия:</b>
• Отправьте PDF файл для анализа чека
• /my_checks - Посмотреть все чеки
• /my_stats - Посмотреть статистику
• /help - Справка по командам

<b>Последняя активность:</b>
{dashboard_data.get('last_check_date', 'Нет активности')}
"""
            
            await update.message.reply_text(dashboard_text, parse_mode='HTML')
            self.track_metrics("my_dashboard_command", "success")
            
        except Exception as e:
            self.logger.error(f"Error in my_dashboard command: {e}")
            await self.send_error_message(update, context, "Не удалось открыть панель управления")
            self.track_metrics("my_dashboard_command", "error")
    
    async def handle_admin_stats(self, update: Update, context: CallbackContext) -> None:
        """Handle /admin_stats command."""
        try:
            user_context = self.get_user_context(update)
            self.log_user_action(update, "admin_stats_command", **user_context)
            
            # Check if user is admin
            if not await self.user_service.is_admin(user_context['user_id']):
                await update.message.reply_text("❌ У вас нет прав администратора.")
                return
            
            # Get admin statistics
            admin_stats = await self.user_service.get_admin_statistics()
            
            stats_text = f"""
👑 <b>Административная статистика</b>

<b>Пользователи:</b>
• Всего: {admin_stats.get('total_users', 0)}
• Активных: {admin_stats.get('active_users', 0)}

<b>Чеки:</b>
• Всего: {admin_stats.get('total_checks', 0)}
• Подлинных: {admin_stats.get('authentic_checks', 0)}
• Поддельных: {admin_stats.get('fake_checks', 0)}

<b>Компании:</b>
• Всего: {admin_stats.get('total_companies', 0)}

<b>Система:</b>
• Статус: {admin_stats.get('system_status', 'Неизвестно')}
• Последняя активность: {admin_stats.get('last_activity', 'Неизвестно')}
"""
            
            await update.message.reply_text(stats_text, parse_mode='HTML')
            self.track_metrics("admin_stats_command", "success")
            
        except Exception as e:
            self.logger.error(f"Error in admin_stats command: {e}")
            await self.send_error_message(update, context, "Не удалось получить административную статистику")
            self.track_metrics("admin_stats_command", "error")
