"""
Обработчик callback-запросов от inline-кнопок Telegram бота.
"""
import logging
from typing import Dict, Any, Callable, Optional
from telegram import Update, CallbackQuery
from telegram.ext import CallbackContext

from src.bot import callback_messages
from src.bot.ui import keyboards as kb
from src.bot.ui.quick_replies import (
    create_category_keyboard,
    get_faq_answer,
    format_faq_message,
    get_faq_categories,
)
from src.bot.ui.navigation import (
    add_to_navigation_history,
    create_context_navigation_keyboard,
    format_navigation_message,
)
from src.db.legacy_bot_api import update_notification_settings

logger = logging.getLogger(__name__)


class CallbackHandler:
    """Обработчик callback-запросов для inline-кнопок."""
    
    def __init__(self):
        self.callback_handlers = {
            # Навигация
            'nav_main': self._handle_nav_main,
            'nav_back': self._handle_nav_back,
            'nav_stats': self._handle_nav_stats,
            'nav_company': self._handle_nav_company,
            'nav_settings': self._handle_nav_settings,
            
            # Команды
            'cmd_my_stats': self._handle_cmd_my_stats,
            'cmd_my_checks': self._handle_cmd_my_checks,
            'cmd_my_dashboard': self._handle_cmd_my_dashboard,
            'cmd_help': self._handle_cmd_help,
            'cmd_achievements': self._handle_cmd_achievements,
            'cmd_faq': self._handle_cmd_faq,
            'cmd_notifications': self._handle_cmd_notifications,
            'cmd_change_company': self._handle_cmd_change_company,
            'cmd_create_company': self._handle_cmd_create_company,
            
            # Меню
            'menu_company': self._handle_menu_company,
            'menu_settings': self._handle_menu_settings,
            
            # FAQ
            'faq_category_': self._handle_faq_category,
            'faq_question_': self._handle_faq_question,
            'faq_categories': self._handle_faq_categories,
            'faq_search': self._handle_faq_search,
            'faq_how_to_upload': self._handle_faq_how_to_upload,
            
            # Загрузка
            'upload_help': self._handle_upload_help,
            'upload_pdf': self._handle_upload_pdf,
            'upload_another': self._handle_upload_another,
            'cancel_upload': self._handle_cancel_upload,
            
            # Помощь при ошибках
            'help_check_account': self._handle_help_check_account,
            'help_reauthorize': self._handle_help_reauthorize,
            'help_support': self._handle_help_support,
            
            # Статистика
            'detailed_stats': self._handle_detailed_stats,
            'leaderboard': self._handle_leaderboard,
            'charts': self._handle_charts,
            'check_history': self._handle_check_history,
            
            # Достижения
            'all_achievements': self._handle_all_achievements,
            'achievement_progress': self._handle_achievement_progress,
            'next_achievement': self._handle_next_achievement,
            'achievement_stats': self._handle_achievement_stats,
            
            # Компания
            'company_members': self._handle_company_members,
            'company_stats': self._handle_company_stats,
            'company_settings': self._handle_company_settings,
            'manage_members': self._handle_manage_members,
            
            # Действия
            'review_suspicious': self._handle_review_suspicious,
            'user_profile': self._handle_user_profile,
            'system_settings': self._handle_system_settings,
            
            # Подтверждения
            "confirm_": self._handle_confirm_action,
            "cancel_action": self._handle_cancel_action,
            # Навигация / FAQ (кнопки из keyboards и navigation.py)
            "nav_breadcrumbs": self._handle_nav_breadcrumbs,
            "menu_company_info": self._handle_menu_company,
            "faq_authentic": self._handle_faq_authentic,
            "faq_suspicious": self._handle_faq_suspicious,
            "faq_company": self._handle_faq_company,
            "faq_technical": self._handle_faq_technical,
            "faq_other": self._handle_faq_other,
            "faq_file_requirements": self._handle_faq_file_requirements,
            "faq_upload_tips": self._handle_faq_upload_tips,
            "nav_contact": self._handle_nav_contact,
            "nav_tutorial": self._handle_nav_tutorial,
            "notif_enable": self._handle_notif_enable,
            "notif_disable": self._handle_notif_disable,
        }
        # Алиасы callback_data из navigation.py → те же обработчики
        _alias_map = (
            ("nav_checks", "cmd_my_checks"),
            ("nav_my_checks", "cmd_my_checks"),
            ("nav_detailed_stats", "detailed_stats"),
            ("nav_leaderboard", "leaderboard"),
            ("nav_charts", "charts"),
            ("nav_check_history", "check_history"),
            ("nav_company_members", "company_members"),
            ("nav_company_stats", "company_stats"),
            ("nav_company_settings", "company_settings"),
            ("nav_notifications", "cmd_notifications"),
            ("nav_profile", "user_profile"),
            ("nav_system_settings", "system_settings"),
            ("nav_faq", "cmd_faq"),
        )
        for alias, key in _alias_map:
            self.callback_handlers[alias] = self.callback_handlers[key]

    def handle_callback(self, update: Update, context: CallbackContext) -> None:
        """
        Основной обработчик callback-запросов.
        
        Args:
            update: Telegram update
            context: Callback context
        """
        query = update.callback_query
        if not query:
            return
        
        # Подтверждаем получение callback
        query.answer()
        
        callback_data = query.data
        logger.info(f"Handling callback: {callback_data}")
        
        # Ищем обработчик для callback_data
        handler = self._find_handler(callback_data)
        if handler:
            try:
                handler(query, context)
            except Exception as e:
                logger.error(f"Error handling callback {callback_data}: {e}")
                query.edit_message_text(
                    "❌ Произошла ошибка при обработке запроса. Попробуйте еще раз.",
                    reply_markup=kb.create_main_menu_keyboard(),
                )
        else:
            logger.warning(f"No handler found for callback: {callback_data}")
            query.edit_message_text(
                "❓ Неизвестная команда. Возвращаемся в главное меню.",
                reply_markup=kb.create_main_menu_keyboard(),
            )

    def _find_handler(self, callback_data: str) -> Optional[Callable]:
        if callback_data in self.callback_handlers:
            return self.callback_handlers[callback_data]
        # Только явные префиксные ключи (длинные первыми — без ложных срабатываний)
        prefix_keys = sorted(
            (k for k in self.callback_handlers if k.endswith("_")),
            key=len,
            reverse=True,
        )
        for prefix in prefix_keys:
            if callback_data.startswith(prefix):
                return self.callback_handlers[prefix]
        return None
    
    # Навигация
    def _handle_nav_main(self, query: CallbackQuery, context: CallbackContext):
        """Главное меню — та же клавиатура, что у /start (без отдельной навигационной сетки)."""
        user_id = query.from_user.id
        add_to_navigation_history(user_id, "main")
        query.edit_message_text(
            "🏠 **Главное меню**\n\nВыберите действие:",
            parse_mode="Markdown",
            reply_markup=kb.create_main_menu_keyboard(),
        )
    
    def _handle_nav_back(self, query: CallbackQuery, context: CallbackContext):
        """Возврат на предыдущий экран."""
        user_id = query.from_user.id
        history = context.user_data.get('nav_history', [])
        
        if history:
            previous_section = history.pop()
            context.user_data['nav_history'] = history
            add_to_navigation_history(user_id, previous_section)
            
            # Вызываем соответствующий обработчик
            handler_name = f"_handle_nav_{previous_section}"
            if hasattr(self, handler_name):
                getattr(self, handler_name)(query, context)
                return
        
        # Если нет истории, возвращаемся в главное меню
        self._handle_nav_main(query, context)
    
    def _handle_nav_stats(self, query: CallbackQuery, context: CallbackContext):
        """Переход к статистике."""
        user_id = query.from_user.id
        add_to_navigation_history(user_id, "stats")
        
        message = format_navigation_message(
            "📊 Статистика",
            "Выберите тип статистики:",
            user_id,
            "stats"
        )
        
        keyboard = create_context_navigation_keyboard(user_id, "stats")
        
        query.edit_message_text(
            message,
            parse_mode='Markdown',
            reply_markup=keyboard
        )
    
    def _handle_nav_company(self, query: CallbackQuery, context: CallbackContext):
        """Переход к управлению компанией."""
        user_id = query.from_user.id
        add_to_navigation_history(user_id, "company")
        
        message = format_navigation_message(
            "🏢 Управление компанией",
            "Выберите действие:",
            user_id,
            "company"
        )
        
        keyboard = create_context_navigation_keyboard(user_id, "company")
        
        query.edit_message_text(
            message,
            parse_mode='Markdown',
            reply_markup=keyboard
        )
    
    def _handle_nav_settings(self, query: CallbackQuery, context: CallbackContext):
        """Переход к настройкам."""
        user_id = query.from_user.id
        add_to_navigation_history(user_id, "settings")
        
        message = format_navigation_message(
            "⚙️ Настройки",
            "Выберите раздел настроек:",
            user_id,
            "settings"
        )
        
        keyboard = create_context_navigation_keyboard(user_id, "settings")
        
        query.edit_message_text(
            message,
            parse_mode='Markdown',
            reply_markup=keyboard
        )
    
    # Команды
    def _handle_cmd_my_stats(self, query: CallbackQuery, context: CallbackContext):
        """Обработка команды статистики."""
        text, markup = callback_messages.my_stats_message(query.from_user.id)
        query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)

    def _handle_cmd_my_checks(self, query: CallbackQuery, context: CallbackContext):
        """Обработка команды просмотра чеков."""
        text, markup = callback_messages.my_checks_message(query.from_user.id)
        query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)

    def _handle_cmd_my_dashboard(self, query: CallbackQuery, context: CallbackContext):
        """Обработка команды дашборда."""
        text, markup = callback_messages.my_dashboard_message(query.from_user.id)
        query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)
    
    def _handle_cmd_help(self, query: CallbackQuery, context: CallbackContext):
        """Обработка команды помощи."""
        query.edit_message_text(
            "❓ **Помощь**\n\nЗагрузка PDF, вопросы и настройки:",
            parse_mode="Markdown",
            reply_markup=kb.create_help_keyboard(),
        )
    
    def _handle_cmd_achievements(self, query: CallbackQuery, context: CallbackContext):
        """Обработка команды достижений."""
        query.edit_message_text(
            "🏆 **Достижения**\n\nКоманда: /achievements",
            parse_mode="Markdown",
            reply_markup=kb.create_main_menu_keyboard(),
        )
    
    def _handle_cmd_faq(self, query: CallbackQuery, context: CallbackContext):
        """Обработка команды FAQ."""
        query.edit_message_text(
            "📋 **Частые вопросы**\n\nВыберите интересующую тему:",
            parse_mode='Markdown',
            reply_markup=kb.create_faq_keyboard()
        )
    
    def _handle_cmd_notifications(self, query: CallbackQuery, context: CallbackContext):
        """Обработка команды уведомлений."""
        text, markup = callback_messages.notifications_stub_message(query.from_user.id)
        query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)

    def _handle_cmd_change_company(self, query: CallbackQuery, context: CallbackContext):
        text, markup = callback_messages.company_info_message()
        query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)

    def _handle_cmd_create_company(self, query: CallbackQuery, context: CallbackContext):
        text, markup = callback_messages.company_info_message()
        query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)

    # Меню
    def _handle_menu_company(self, query: CallbackQuery, context: CallbackContext):
        """Обработка меню управления компанией."""
        text, markup = callback_messages.company_info_message()
        query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)
    
    def _handle_menu_settings(self, query: CallbackQuery, context: CallbackContext):
        """Обработка меню настроек."""
        from src.db import get_user_by_telegram

        u = get_user_by_telegram(query.from_user.id) or {}
        ud = {
            "is_admin": u.get("role") == "admin",
            "is_super_admin": False,
        }
        query.edit_message_text(
            "⚙️ **Настройки**\n\nВыберите раздел:",
            parse_mode="Markdown",
            reply_markup=kb.create_settings_keyboard(ud),
        )
    
    # FAQ обработчики
    def _handle_faq_categories(self, query: CallbackQuery, context: CallbackContext):
        """Показать категории FAQ."""
        message = "❓ **Часто задаваемые вопросы**\n\n"
        message += "Выберите категорию, которая вас интересует:"
        
        keyboard = kb.create_faq_keyboard()
        
        query.edit_message_text(
            message,
            parse_mode='Markdown',
            reply_markup=keyboard
        )
    
    def _handle_faq_category(self, query: CallbackQuery, context: CallbackContext):
        """Обработка выбора категории FAQ."""
        callback_data = query.data
        category_key = callback_data.replace('faq_category_', '')
        
        categories = get_faq_categories()
        category = categories.get(category_key)
        
        if not category:
            query.edit_message_text(
                "❌ Категория не найдена.",
                parse_mode='Markdown',
                reply_markup=kb.create_faq_keyboard()
            )
            return
        
        message = f"{category['icon']} **{category['title']}**\n\n"
        message += "Выберите интересующий вас вопрос:"
        
        keyboard = create_category_keyboard(category_key)
        
        query.edit_message_text(
            message,
            parse_mode='Markdown',
            reply_markup=keyboard
        )
    
    def _handle_faq_question(self, query: CallbackQuery, context: CallbackContext):
        """Обработка выбора вопроса FAQ."""
        callback_data = query.data
        parts = callback_data.replace('faq_question_', '').split('_')
        
        if len(parts) < 2:
            query.edit_message_text(
                "❌ Неверный формат запроса.",
                parse_mode='Markdown',
                reply_markup=kb.create_faq_keyboard()
            )
            return
        
        category_key = parts[0]
        question_key = '_'.join(parts[1:])
        
        answer = get_faq_answer(category_key, question_key)
        
        if not answer:
            query.edit_message_text(
                "❌ Ответ не найден.",
                parse_mode='Markdown',
                reply_markup=kb.create_faq_keyboard()
            )
            return
        
        # Формируем сообщение
        categories = get_faq_categories()
        category = categories.get(category_key, {})
        category_title = category.get('title', 'Общие вопросы')
        
        message = format_faq_message(category_title, f"Вопрос", answer)
        
        # Создаем клавиатуру для возврата
        keyboard = create_category_keyboard(category_key)
        
        query.edit_message_text(
            message,
            parse_mode='Markdown',
            reply_markup=keyboard
        )
    
    def _handle_faq_search(self, query: CallbackQuery, context: CallbackContext):
        """Обработка поиска FAQ."""
        query.edit_message_text(
            "🔍 **Поиск по FAQ**\n\n"
            "Введите ключевые слова для поиска ответов:",
            parse_mode='Markdown',
            reply_markup=kb.create_faq_keyboard()
        )
    
    def _handle_faq_how_to_upload(self, query: CallbackQuery, context: CallbackContext):
        """Обработка вопроса о загрузке чеков."""
        message = (
            "📤 **Как загрузить чек**\n\n"
            "**Инструкция по загрузке:**\n\n"
            "1. Подготовьте PDF файл с чеком\n"
            "2. Отправьте файл боту (просто перетащите файл в чат)\n"
            "3. Дождитесь обработки (обычно 10-30 секунд)\n"
            "4. Получите результат анализа\n\n"
            "**Требования к файлу:**\n"
            "• Формат: PDF\n"
            "• Размер: до 10 МБ\n"
            "• Качество: четкое изображение чека\n\n"
            "**Советы:**\n"
            "• Убедитесь, что чек хорошо виден\n"
            "• Избегайте размытых или темных изображений\n"
            "• Если файл большой, сожмите его перед загрузкой"
        )
        query.edit_message_text(
            message,
            parse_mode='Markdown',
            reply_markup=kb.create_upload_help_keyboard()
        )
    
    
    # Загрузка
    def _handle_upload_help(self, query: CallbackQuery, context: CallbackContext):
        """Помощь при загрузке."""
        query.edit_message_text(
            "📤 **Помощь при загрузке**\n\nВыберите интересующий раздел:",
            parse_mode='Markdown',
            reply_markup=kb.create_upload_help_keyboard()
        )
    
    def _handle_upload_pdf(self, query: CallbackQuery, context: CallbackContext):
        """Загрузка PDF."""
        query.edit_message_text(
            "📤 **Загрузка чека**\n\nОтправьте PDF файл с чеком для анализа.",
            parse_mode='Markdown',
            reply_markup=kb.create_navigation_keyboard("main")
        )
    
    def _handle_upload_another(self, query: CallbackQuery, context: CallbackContext):
        """Загрузка еще одного файла."""
        self._handle_upload_pdf(query, context)
    
    def _handle_cancel_upload(self, query: CallbackQuery, context: CallbackContext):
        """Отмена загрузки."""
        self._handle_nav_main(query, context)
    
    # Статистика (доп. экраны — дублируют сводку или команду /my_rating)
    def _handle_detailed_stats(self, query: CallbackQuery, context: CallbackContext):
        text, markup = callback_messages.my_stats_message(query.from_user.id)
        query.edit_message_text(
            "📈 **Подробнее**\n\n" + text,
            parse_mode="Markdown",
            reply_markup=markup,
        )

    def _handle_leaderboard(self, query: CallbackQuery, context: CallbackContext):
        query.edit_message_text(
            "🏆 **Рейтинг**\n\nИспользуйте команду /leaderboard или /my_rating.",
            parse_mode="Markdown",
            reply_markup=kb.create_main_menu_keyboard(),
        )

    def _handle_charts(self, query: CallbackQuery, context: CallbackContext):
        query.edit_message_text(
            "📊 **Графики**\n\nДоступны в веб-интерфейсе.",
            parse_mode="Markdown",
            reply_markup=kb.create_main_menu_keyboard(),
        )

    def _handle_check_history(self, query: CallbackQuery, context: CallbackContext):
        self._handle_cmd_my_checks(query, context)
    
    # Достижения
    def _handle_all_achievements(self, query: CallbackQuery, context: CallbackContext):
        query.edit_message_text(
            "🏆 **Достижения**\n\nКоманда: /achievements",
            parse_mode="Markdown",
            reply_markup=kb.create_main_menu_keyboard(),
        )

    def _handle_achievement_progress(self, query: CallbackQuery, context: CallbackContext):
        self._handle_all_achievements(query, context)

    def _handle_next_achievement(self, query: CallbackQuery, context: CallbackContext):
        self._handle_all_achievements(query, context)

    def _handle_achievement_stats(self, query: CallbackQuery, context: CallbackContext):
        self._handle_all_achievements(query, context)
    
    # Компания
    def _handle_company_members(self, query: CallbackQuery, context: CallbackContext):
        query.edit_message_text(
            "👥 **Участники**\n\nСписок пользователей и роли настраиваются в веб-интерфейсе.",
            parse_mode="Markdown",
            reply_markup=kb.create_company_menu_keyboard(),
        )

    def _handle_company_stats(self, query: CallbackQuery, context: CallbackContext):
        self._handle_cmd_my_stats(query, context)

    def _handle_company_settings(self, query: CallbackQuery, context: CallbackContext):
        query.edit_message_text(
            "⚙️ **Компания**\n\nНастройки организации — в веб-интерфейсе.",
            parse_mode="Markdown",
            reply_markup=kb.create_company_menu_keyboard(),
        )

    def _handle_manage_members(self, query: CallbackQuery, context: CallbackContext):
        self._handle_company_members(query, context)
    
    # Действия
    def _handle_review_suspicious(self, query: CallbackQuery, context: CallbackContext):
        query.edit_message_text(
            "⚠️ **Подозрительные документы**\n\nКоманда: /review_needed (при наличии прав).",
            parse_mode="Markdown",
            reply_markup=kb.create_main_menu_keyboard(),
        )

    def _handle_user_profile(self, query: CallbackQuery, context: CallbackContext):
        text, markup = callback_messages.user_profile_message(query.from_user.id)
        query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)

    def _handle_system_settings(self, query: CallbackQuery, context: CallbackContext):
        query.edit_message_text(
            "🔧 **Система**\n\nАдминистрирование сервера — через веб-панель.",
            parse_mode="Markdown",
            reply_markup=kb.create_main_menu_keyboard(),
        )
    
    def _handle_nav_breadcrumbs(self, query: CallbackQuery, context: CallbackContext):
        query.answer("Текущий раздел отмечен в сообщении выше.", show_alert=False)

    def _handle_faq_authentic(self, query: CallbackQuery, context: CallbackContext):
        text = (
            "✅ **Подлинный документ**\n\n"
            "Система оценивает PDF по признакам подлинности. "
            "Статус «подлинный» не заменяет экспертизу банка."
        )
        query.edit_message_text(
            text, parse_mode="Markdown", reply_markup=kb.create_help_keyboard()
        )

    def _handle_faq_suspicious(self, query: CallbackQuery, context: CallbackContext):
        text = (
            "⚠️ **Подозрительный документ**\n\n"
            "Рекомендуем сверить с выпиской или обратиться в банк."
        )
        query.edit_message_text(
            text, parse_mode="Markdown", reply_markup=kb.create_help_keyboard()
        )

    def _handle_faq_company(self, query: CallbackQuery, context: CallbackContext):
        text, markup = callback_messages.company_info_message()
        query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)

    def _handle_faq_technical(self, query: CallbackQuery, context: CallbackContext):
        self._handle_help_support(query, context)

    def _handle_faq_other(self, query: CallbackQuery, context: CallbackContext):
        query.edit_message_text(
            "❓ **Другие вопросы**\n\nКоманда /faq или раздел помощи.",
            parse_mode="Markdown",
            reply_markup=kb.create_help_keyboard(),
        )

    def _handle_faq_file_requirements(self, query: CallbackQuery, context: CallbackContext):
        text = (
            "📋 **Требования к файлу**\n\n"
            "• Формат: PDF\n"
            "• Размер: до 10 МБ\n"
            "• Чёткое изображение чека"
        )
        query.edit_message_text(
            text, parse_mode="Markdown", reply_markup=kb.create_upload_help_keyboard()
        )

    def _handle_faq_upload_tips(self, query: CallbackQuery, context: CallbackContext):
        text = (
            "💡 **Советы**\n\n"
            "• Сканируйте при хорошем освещении\n"
            "• Избегайте обрезки краёв\n"
            "• При необходимости сожмите PDF"
        )
        query.edit_message_text(
            text, parse_mode="Markdown", reply_markup=kb.create_upload_help_keyboard()
        )

    def _handle_nav_contact(self, query: CallbackQuery, context: CallbackContext):
        query.edit_message_text(
            "📞 **Контакты**\n\nОбратитесь к администратору вашей организации.",
            parse_mode="Markdown",
            reply_markup=kb.create_main_menu_keyboard(),
        )

    def _handle_nav_tutorial(self, query: CallbackQuery, context: CallbackContext):
        self._handle_faq_how_to_upload(query, context)

    def _handle_notif_enable(self, query: CallbackQuery, context: CallbackContext):
        update_notification_settings(query.from_user.id, True)
        query.edit_message_text(
            "🔔 Уведомления включены.",
            reply_markup=kb.create_main_menu_keyboard(),
        )

    def _handle_notif_disable(self, query: CallbackQuery, context: CallbackContext):
        update_notification_settings(query.from_user.id, False)
        query.edit_message_text(
            "🔕 Уведомления выключены.",
            reply_markup=kb.create_main_menu_keyboard(),
        )

    # Подтверждения
    def _handle_confirm_action(self, query: CallbackQuery, context: CallbackContext):
        """Подтверждение действия."""
        query.edit_message_text(
            "✅ **Готово.**\n\nДальнейшие действия — в меню ниже.",
            parse_mode="Markdown",
            reply_markup=kb.create_main_menu_keyboard(),
        )
    
    def _handle_cancel_action(self, query: CallbackQuery, context: CallbackContext):
        """Отмена действия."""
        query.edit_message_text(
            "❌ **Действие отменено**\n\nВозвращаемся в главное меню.",
            parse_mode='Markdown',
            reply_markup=kb.create_main_menu_keyboard()
        )
    
    # Помощь при ошибках
    def _handle_help_check_account(self, query: CallbackQuery, context: CallbackContext):
        """Проверка аккаунта пользователя."""
        user_id = query.from_user.id
        message = (
            "👤 **Проверка аккаунта**\n\n"
            f"Ваш ID: `{user_id}`\n\n"
            "**Статус аккаунта:**\n"
            "✅ Аккаунт активен\n\n"
            "Если у вас возникли проблемы с авторизацией:\n"
            "1. Проверьте, что вы зарегистрированы в системе\n"
            "2. Убедитесь, что вы используете правильный аккаунт\n"
            "3. Попробуйте перезапустить бота командой /start\n\n"
            "Если проблема сохраняется, обратитесь в поддержку."
        )
        query.edit_message_text(
            message,
            parse_mode='Markdown',
            reply_markup=kb.create_help_keyboard()
        )
    
    def _handle_help_reauthorize(self, query: CallbackQuery, context: CallbackContext):
        """Помощь по повторной авторизации."""
        message = (
            "🔐 **Повторная авторизация**\n\n"
            "Для повторной авторизации выполните следующие шаги:\n\n"
            "1. Отправьте команду /start\n"
            "2. Если вы не зарегистрированы, используйте /register\n"
            "3. Введите данные вашей компании\n"
            "4. Дождитесь подтверждения регистрации\n\n"
            "**Важно:** Убедитесь, что вы используете правильные данные компании."
        )
        query.edit_message_text(
            message,
            parse_mode='Markdown',
            reply_markup=kb.create_help_keyboard()
        )
    
    def _handle_help_support(self, query: CallbackQuery, context: CallbackContext):
        """Помощь и поддержка."""
        message = (
            "🆘 **Техническая поддержка**\n\n"
            "Если у вас возникли проблемы:\n\n"
            "**1. Частые вопросы:**\n"
            "Используйте команду /help или кнопку FAQ\n\n"
            "**2. Проблемы с загрузкой:**\n"
            "Проверьте формат файла (должен быть PDF)\n"
            "Убедитесь, что размер файла не превышает 10 МБ\n\n"
            "**3. Ошибки авторизации:**\n"
            "Попробуйте перезапустить бота командой /start\n"
            "Проверьте правильность данных компании\n\n"
            "**4. Другие проблемы:**\n"
            "Опишите проблему администратору вашей компании"
        )
        query.edit_message_text(
            message,
            parse_mode='Markdown',
            reply_markup=kb.create_help_keyboard()
        )


# Глобальный экземпляр обработчика
callback_handler = CallbackHandler()


def handle_callback_query(update: Update, context: CallbackContext) -> None:
    """
    Функция для обработки callback-запросов.
    
    Args:
        update: Telegram update
        context: Callback context
    """
    callback_handler.handle_callback(update, context)
