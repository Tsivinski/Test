"""
Модуль для создания inline-клавиатур Telegram бота.
"""
from typing import Dict, Any, List
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def create_main_menu_keyboard() -> InlineKeyboardMarkup:
    """Главное меню: загрузка, чеки, статистика, помощь (без компании/настроек/дашборда)."""
    keyboard = [
        [
            InlineKeyboardButton("📊 Моя статистика", callback_data="cmd_my_stats"),
            InlineKeyboardButton("📄 Мои чеки", callback_data="cmd_my_checks"),
        ],
        [
            InlineKeyboardButton("📩 Загрузить чек", callback_data="upload_help"),
            InlineKeyboardButton("❓ Помощь", callback_data="cmd_help"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def create_company_menu_keyboard() -> InlineKeyboardMarkup:
    """
    Создание меню управления компанией.
    
    Returns:
        InlineKeyboardMarkup: Меню управления компанией
    """
    keyboard = [
        [
            InlineKeyboardButton(
                "ℹ️ Компания и доступ",
                callback_data="menu_company_info",
            ),
        ],
        [
            InlineKeyboardButton("🔙 Главное меню", callback_data="nav_main"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def create_upload_help_keyboard() -> InlineKeyboardMarkup:
    """
    Создание клавиатуры помощи при загрузке PDF.
    
    Returns:
        InlineKeyboardMarkup: Клавиатура помощи при загрузке
    """
    keyboard = [
        [
            InlineKeyboardButton("📋 Требования к файлу", callback_data="faq_file_requirements"),
            InlineKeyboardButton("💡 Советы по загрузке", callback_data="faq_upload_tips")
        ],
        [
            InlineKeyboardButton("❌ Отмена", callback_data="cancel_upload")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def create_after_upload_keyboard() -> InlineKeyboardMarkup:
    """После загрузки: ещё файл, история, главное меню."""
    keyboard = [
        [
            InlineKeyboardButton("📩 Загрузить ещё", callback_data="upload_another"),
            InlineKeyboardButton("📄 Мои чеки", callback_data="cmd_my_checks"),
        ],
        [
            InlineKeyboardButton("🏠 Главное меню", callback_data="nav_main"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def create_dashboard_keyboard(user_data: Dict[str, Any], company_data: Dict[str, Any]) -> InlineKeyboardMarkup:
    """
    Те же действия, что главное меню, плюс подсказки по ситуации (без лишних веток).
    """
    rows: List[List[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton("📊 Моя статистика", callback_data="cmd_my_stats"),
            InlineKeyboardButton("📄 Мои чеки", callback_data="cmd_my_checks"),
        ],
        [
            InlineKeyboardButton("📩 Загрузить чек", callback_data="upload_help"),
            InlineKeyboardButton("❓ Помощь", callback_data="cmd_help"),
        ],
    ]
    if company_data.get("suspicious_count", 0) > 0:
        rows.append(
            [
                InlineKeyboardButton(
                    "⚠️ Подозрительные",
                    callback_data="review_suspicious",
                ),
            ]
        )
    if company_data.get("checks_count", 0) == 0:
        rows.append(
            [
                InlineKeyboardButton(
                    "💡 Как загрузить",
                    callback_data="faq_how_to_upload",
                ),
            ]
        )
    return InlineKeyboardMarkup(rows)


def create_help_keyboard() -> InlineKeyboardMarkup:
    """Короткая помощь: загрузка, полный FAQ, настройки, главное меню."""
    keyboard = [
        [
            InlineKeyboardButton("📤 Как загрузить", callback_data="faq_how_to_upload"),
            InlineKeyboardButton("📋 Все вопросы (FAQ)", callback_data="cmd_faq"),
        ],
        [
            InlineKeyboardButton("⚙️ Уведомления и профиль", callback_data="menu_settings"),
        ],
        [
            InlineKeyboardButton("🏠 Главное меню", callback_data="nav_main"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def create_settings_keyboard(user_data: Dict[str, Any]) -> InlineKeyboardMarkup:
    """
    Создание клавиатуры настроек.
    
    Args:
        user_data: Данные пользователя
        
    Returns:
        InlineKeyboardMarkup: Клавиатура настроек
    """
    keyboard = [
        [
            InlineKeyboardButton("🔔 Уведомления", callback_data="cmd_notifications"),
            InlineKeyboardButton("👤 Профиль", callback_data="user_profile")
        ]
    ]
    
    # Административные настройки
    if user_data.get('is_admin'):
        keyboard.append([
            InlineKeyboardButton("🏢 Настройки компании", callback_data="company_settings"),
            InlineKeyboardButton("👥 Управление участниками", callback_data="manage_members")
        ])
    
    # Суперадмин настройки
    if user_data.get('is_super_admin'):
        keyboard.append([
            InlineKeyboardButton("🔧 Системные настройки", callback_data="system_settings")
        ])
    
    keyboard.append([
        InlineKeyboardButton("🔙 Назад", callback_data="nav_back")
    ])
    
    return InlineKeyboardMarkup(keyboard)


def create_faq_keyboard() -> InlineKeyboardMarkup:
    """
    Создание клавиатуры FAQ.
    
    Returns:
        InlineKeyboardMarkup: Клавиатура FAQ
    """
    keyboard = [
        [
            InlineKeyboardButton("📤 Загрузка чеков", callback_data="faq_how_to_upload"),
            InlineKeyboardButton("✅ Подлинность чеков", callback_data="faq_authentic")
        ],
        [
            InlineKeyboardButton("⚠️ Подозрительные чеки", callback_data="faq_suspicious"),
            InlineKeyboardButton("🏢 Компании", callback_data="faq_company")
        ],
        [
            InlineKeyboardButton("🔧 Техническая поддержка", callback_data="faq_technical"),
            InlineKeyboardButton("❓ Другие вопросы", callback_data="faq_other")
        ],
        [
            InlineKeyboardButton("🔙 Назад", callback_data="nav_back")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def create_navigation_keyboard(_current_section: str = "main") -> InlineKeyboardMarkup:
    """После подсказки к загрузке — только возврат в главное меню."""
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🏠 Главное меню", callback_data="nav_main")]]
    )


def create_confirmation_keyboard(action: str, confirm_text: str = "✅ Да", cancel_text: str = "❌ Нет") -> InlineKeyboardMarkup:
    """
    Создание клавиатуры подтверждения действия.
    
    Args:
        action: Действие для подтверждения
        confirm_text: Текст кнопки подтверждения
        cancel_text: Текст кнопки отмены
        
    Returns:
        InlineKeyboardMarkup: Клавиатура подтверждения
    """
    keyboard = [
        [
            InlineKeyboardButton(confirm_text, callback_data=f"confirm_{action}"),
            InlineKeyboardButton(cancel_text, callback_data="cancel_action")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def create_pagination_keyboard(
    current_page: int, 
    total_pages: int, 
    callback_prefix: str,
    show_first_last: bool = True
) -> InlineKeyboardMarkup:
    """
    Создание клавиатуры пагинации.
    
    Args:
        current_page: Текущая страница (начиная с 1)
        total_pages: Общее количество страниц
        callback_prefix: Префикс для callback_data
        show_first_last: Показывать кнопки "Первая" и "Последняя"
        
    Returns:
        InlineKeyboardMarkup: Клавиатура пагинации
    """
    keyboard = []
    
    # Кнопки навигации
    nav_buttons = []
    
    if show_first_last and current_page > 2:
        nav_buttons.append(InlineKeyboardButton("⏮️", callback_data=f"{callback_prefix}_page_1"))
    
    if current_page > 1:
        nav_buttons.append(InlineKeyboardButton("⬅️", callback_data=f"{callback_prefix}_page_{current_page - 1}"))
    
    nav_buttons.append(InlineKeyboardButton(f"{current_page}/{total_pages}", callback_data="current_page"))
    
    if current_page < total_pages:
        nav_buttons.append(InlineKeyboardButton("➡️", callback_data=f"{callback_prefix}_page_{current_page + 1}"))
    
    if show_first_last and current_page < total_pages - 1:
        nav_buttons.append(InlineKeyboardButton("⏭️", callback_data=f"{callback_prefix}_page_{total_pages}"))
    
    if nav_buttons:
        keyboard.append(nav_buttons)
    
    # Кнопка назад
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="nav_back")])
    
    return InlineKeyboardMarkup(keyboard)
