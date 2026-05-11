"""
Модуль навигации с хлебными крошками для Telegram бота.
"""
import logging
from typing import Dict, List, Any, Optional
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

logger = logging.getLogger(__name__)


class NavigationSystem:
    """Система навигации с хлебными крошками."""
    
    def __init__(self):
        self.navigation_history = {}
        self.breadcrumb_separator = " › "
        
        # Определяем структуру навигации
        self.navigation_structure = {
            "main": {
                "title": "🏠 Главная",
                "parent": None,
                "children": ["stats", "checks", "company", "settings", "help", "faq"]
            },
            "stats": {
                "title": "📊 Статистика",
                "parent": "main",
                "children": ["check_history"],
            },
            "checks": {
                "title": "📄 Чеки",
                "parent": "main",
                "children": ["my_checks", "upload_check", "check_details"]
            },
            "company": {
                "title": "🏢 Компания",
                "parent": "main",
                "children": ["company_members", "company_stats", "company_settings", "change_company", "create_company"]
            },
            "settings": {
                "title": "⚙️ Настройки",
                "parent": "main",
                "children": ["notifications", "profile", "system_settings"]
            },
            "help": {
                "title": "❓ Помощь",
                "parent": "main",
                "children": ["faq", "contact", "tutorial"]
            },
            "faq": {
                "title": "📋 FAQ",
                "parent": "help",
                "children": ["getting_started", "features", "troubleshooting", "admin"]
            },
            "detailed_stats": {
                "title": "📈 Детальная статистика",
                "parent": "stats",
                "children": []
            },
            "leaderboard": {
                "title": "🏆 Таблица лидеров",
                "parent": "stats",
                "children": []
            },
            "charts": {
                "title": "📊 Графики",
                "parent": "stats",
                "children": []
            },
            "check_history": {
                "title": "📄 История чеков",
                "parent": "stats",
                "children": []
            },
            "my_checks": {
                "title": "📄 Мои чеки",
                "parent": "checks",
                "children": []
            },
            "upload_check": {
                "title": "📤 Загрузка чека",
                "parent": "checks",
                "children": []
            },
            "check_details": {
                "title": "🔍 Детали чека",
                "parent": "checks",
                "children": []
            },
            "company_members": {
                "title": "👥 Участники компании",
                "parent": "company",
                "children": []
            },
            "company_stats": {
                "title": "📊 Статистика компании",
                "parent": "company",
                "children": []
            },
            "company_settings": {
                "title": "⚙️ Настройки компании",
                "parent": "company",
                "children": []
            },
            "change_company": {
                "title": "🔄 Смена компании",
                "parent": "company",
                "children": []
            },
            "create_company": {
                "title": "➕ Создание компании",
                "parent": "company",
                "children": []
            },
            "notifications": {
                "title": "🔔 Уведомления",
                "parent": "settings",
                "children": []
            },
            "profile": {
                "title": "👤 Профиль",
                "parent": "settings",
                "children": []
            },
            "system_settings": {
                "title": "🔧 Системные настройки",
                "parent": "settings",
                "children": []
            },
            "contact": {
                "title": "📞 Контакты",
                "parent": "help",
                "children": []
            },
            "tutorial": {
                "title": "🎓 Обучение",
                "parent": "help",
                "children": []
            },
            "getting_started": {
                "title": "🚀 Начало работы",
                "parent": "faq",
                "children": []
            },
            "features": {
                "title": "⚡ Возможности",
                "parent": "faq",
                "children": []
            },
            "troubleshooting": {
                "title": "🔧 Решение проблем",
                "parent": "faq",
                "children": []
            },
            "admin": {
                "title": "👑 Администрирование",
                "parent": "faq",
                "children": []
            }
        }
    
    def add_to_history(self, user_id: int, section: str) -> None:
        """Добавить раздел в историю навигации пользователя."""
        if user_id not in self.navigation_history:
            self.navigation_history[user_id] = []
        
        # Удаляем дубликаты
        if section in self.navigation_history[user_id]:
            self.navigation_history[user_id].remove(section)
        
        # Добавляем в конец
        self.navigation_history[user_id].append(section)
        
        # Ограничиваем размер истории
        if len(self.navigation_history[user_id]) > 10:
            self.navigation_history[user_id] = self.navigation_history[user_id][-10:]
    
    def get_navigation_history(self, user_id: int) -> List[str]:
        """Получить историю навигации пользователя."""
        return self.navigation_history.get(user_id, [])
    
    def get_breadcrumbs(self, user_id: int, current_section: str) -> str:
        """Получить хлебные крошки для текущего раздела."""
        history = self.get_navigation_history(user_id)
        
        if not history:
            return self.navigation_structure.get(current_section, {}).get("title", "🏠 Главная")
        
        # Строим путь от корня до текущего раздела
        breadcrumb_parts = []
        
        # Добавляем корневой раздел
        root_section = "main"
        if root_section in self.navigation_structure:
            breadcrumb_parts.append(self.navigation_structure[root_section]["title"])
        
        # Добавляем промежуточные разделы из истории
        for section in history[:-1]:  # Исключаем игнорируем текущий раздел
            if section in self.navigation_structure:
                breadcrumb_parts.append(self.navigation_structure[section]["title"])
        
        # Добавляем текущий раздел
        if current_section in self.navigation_structure:
            breadcrumb_parts.append(self.navigation_structure[current_section]["title"])
        
        return self.breadcrumb_separator.join(breadcrumb_parts)
    
    def get_parent_section(self, section: str) -> Optional[str]:
        """Получить родительский раздел."""
        return self.navigation_structure.get(section, {}).get("parent")
    
    def get_children_sections(self, section: str) -> List[str]:
        """Получить дочерние разделы."""
        return self.navigation_structure.get(section, {}).get("children", [])
    
    def create_navigation_keyboard(self, user_id: int, current_section: str, user_data: Optional[Dict[str, Any]] = None) -> InlineKeyboardMarkup:
        """Создать клавиатуру навигации с хлебными крошками."""
        keyboard = []
        
        # Хлебные крошки
        breadcrumbs = self.get_breadcrumbs(user_id, current_section)
        if breadcrumbs:
            keyboard.append([
                InlineKeyboardButton(breadcrumbs, callback_data="nav_breadcrumbs")
            ])
        
        # Кнопка "Назад"
        parent_section = self.get_parent_section(current_section)
        if parent_section:
            parent_title = self.navigation_structure.get(parent_section, {}).get("title", "Назад")
            keyboard.append([
                InlineKeyboardButton(f"⬅️ {parent_title}", callback_data=f"nav_{parent_section}")
            ])
        
        # Дочерние разделы
        children = self.get_children_sections(current_section)
        if children:
            # Группируем дочерние разделы по 2 в ряд
            for i in range(0, len(children), 2):
                row = []
                for j in range(2):
                    if i + j < len(children):
                        child_section = children[i + j]
                        child_title = self.navigation_structure.get(child_section, {}).get("title", child_section)
                        row.append(InlineKeyboardButton(child_title, callback_data=f"nav_{child_section}"))
                if row:
                    keyboard.append(row)
        
        # Кнопка "Главная"
        if current_section != "main":
            keyboard.append([
                InlineKeyboardButton("🏠 Главная", callback_data="nav_main")
            ])
        
        return InlineKeyboardMarkup(keyboard)
    
    def create_quick_navigation_keyboard(self, user_id: int, current_section: str) -> InlineKeyboardMarkup:
        """Создать быструю навигационную клавиатуру."""
        keyboard = []
        
        # Основные разделы (скрываем текущий)
        main_sections = ["stats", "checks", "company", "settings", "help"]
        
        for section in main_sections:
            if section != current_section:
                title = self.navigation_structure.get(section, {}).get("title", section)
                keyboard.append([
                    InlineKeyboardButton(title, callback_data=f"nav_{section}")
                ])
        
        # Кнопка "Главная"
        if current_section != "main":
            keyboard.append([
                InlineKeyboardButton("🏠 Главная", callback_data="nav_main")
            ])
        
        return InlineKeyboardMarkup(keyboard)
    
    def create_context_navigation_keyboard(self, user_id: int, current_section: str, context_data: Optional[Dict[str, Any]] = None) -> InlineKeyboardMarkup:
        """Создать контекстную навигационную клавиатуру."""
        keyboard = []
        
        # Хлебные крошки (на главной не показываем — совпадает с /start)
        breadcrumbs = self.get_breadcrumbs(user_id, current_section)
        if breadcrumbs and current_section != "main":
            keyboard.append([
                InlineKeyboardButton(breadcrumbs, callback_data="nav_breadcrumbs")
            ])
        
        # Контекстные действия на основе текущего раздела
        if current_section == "main":
            keyboard.extend([
                [
                    InlineKeyboardButton("📊 Моя статистика", callback_data="cmd_my_stats"),
                    InlineKeyboardButton("📄 Мои чеки", callback_data="cmd_my_checks"),
                ],
                [
                    InlineKeyboardButton("📩 Загрузить чек", callback_data="upload_help"),
                    InlineKeyboardButton("❓ Помощь", callback_data="cmd_help"),
                ],
            ])
        elif current_section == "stats":
            keyboard.extend([
                [InlineKeyboardButton("📄 История документов", callback_data="nav_check_history")],
            ])
        elif current_section == "checks":
            keyboard.extend([
                [InlineKeyboardButton("📩 Загрузить чек", callback_data="upload_help")],
                [InlineKeyboardButton("📄 Мои чеки", callback_data="nav_my_checks")],
            ])
        elif current_section == "company":
            keyboard.extend([
                [InlineKeyboardButton("👥 Участники", callback_data="nav_company_members")],
                [InlineKeyboardButton("📊 Статистика компании", callback_data="nav_company_stats")],
                [InlineKeyboardButton("⚙️ Настройки компании", callback_data="nav_company_settings")]
            ])
        elif current_section == "settings":
            keyboard.extend([
                [InlineKeyboardButton("🔔 Уведомления", callback_data="nav_notifications")],
                [InlineKeyboardButton("👤 Профиль", callback_data="nav_profile")],
            ])
        elif current_section == "help":
            keyboard.extend([
                [InlineKeyboardButton("📋 FAQ", callback_data="nav_faq")],
                [InlineKeyboardButton("📞 Контакты", callback_data="nav_contact")],
                [InlineKeyboardButton("🎓 Обучение", callback_data="nav_tutorial")]
            ])
        
        # Кнопка "Назад"
        parent_section = self.get_parent_section(current_section)
        if parent_section:
            parent_title = self.navigation_structure.get(parent_section, {}).get("title", "Назад")
            keyboard.append([
                InlineKeyboardButton(f"⬅️ {parent_title}", callback_data=f"nav_{parent_section}")
            ])
        
        # Кнопка "Главная"
        if current_section != "main":
            keyboard.append([
                InlineKeyboardButton("🏠 Главная", callback_data="nav_main")
            ])
        
        return InlineKeyboardMarkup(keyboard)


# Глобальный экземпляр системы навигации
navigation_system = NavigationSystem()


def add_to_navigation_history(user_id: int, section: str) -> None:
    """Добавить раздел в историю навигации пользователя."""
    navigation_system.add_to_history(user_id, section)


def get_navigation_breadcrumbs(user_id: int, current_section: str) -> str:
    """Получить хлебные крошки для текущего раздела."""
    return navigation_system.get_breadcrumbs(user_id, current_section)


def create_navigation_keyboard(user_id: int, current_section: str, user_data: Optional[Dict[str, Any]] = None) -> InlineKeyboardMarkup:
    """Создать клавиатуру навигации с хлебными крошками."""
    return navigation_system.create_navigation_keyboard(user_id, current_section, user_data)


def create_quick_navigation_keyboard(user_id: int, current_section: str) -> InlineKeyboardMarkup:
    """Создать быструю навигационную клавиатуру."""
    return navigation_system.create_quick_navigation_keyboard(user_id, current_section)


def create_context_navigation_keyboard(user_id: int, current_section: str, context_data: Optional[Dict[str, Any]] = None) -> InlineKeyboardMarkup:
    """Создать контекстную навигационную клавиатуру."""
    return navigation_system.create_context_navigation_keyboard(user_id, current_section, context_data)


def format_navigation_message(title: str, content: str, user_id: int, current_section: str) -> str:
    """Форматировать сообщение с навигацией."""
    breadcrumbs = get_navigation_breadcrumbs(user_id, current_section)
    
    message = f"**{title}**\n\n"
    if breadcrumbs and breadcrumbs != title:
        message += f"📍 {breadcrumbs}\n\n"
    
    message += content
    
    return message
