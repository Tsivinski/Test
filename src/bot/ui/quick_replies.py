"""
Модуль быстрых ответов (FAQ) для Telegram бота.
"""
import logging
from typing import Dict, List, Any, Optional
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

logger = logging.getLogger(__name__)


class QuickRepliesSystem:
    """Система быстрых ответов и FAQ."""
    
    def __init__(self):
        self.faq_categories = {
            "getting_started": {
                "title": "🚀 Начало работы",
                "icon": "🚀",
                "questions": {
                    "how_to_register": {
                        "question": "Как зарегистрироваться?",
                        "answer": """Для регистрации выполните следующие шаги:

1️⃣ Отправьте команду /register
2️⃣ Введите ваше имя
3️⃣ Введите вашу фамилию
4️⃣ Введите название компании
5️⃣ Введите пароль для компании

Если компания уже существует, введите правильный пароль для подключения.""",
                        "keywords": ["регистрация", "регистрироваться", "как начать"]
                    },
                    "how_to_upload": {
                        "question": "Как загрузить чек?",
                        "answer": """Для загрузки чека:

1️⃣ Зарегистрируйтесь в системе
2️⃣ Отправьте PDF файл чека боту
3️⃣ Дождитесь анализа (обычно 10-30 секунд)
4️⃣ Получите результат с оценкой подлинности

Поддерживаются только PDF файлы размером до 10 МБ.""",
                        "keywords": ["загрузка", "чек", "pdf", "как загрузить"]
                    },
                    "supported_formats": {
                        "question": "Какие форматы поддерживаются?",
                        "answer": """Поддерживаются только PDF файлы:

✅ PDF файлы
❌ JPG, PNG, DOC, DOCX и другие форматы

Максимальный размер файла: 10 МБ""",
                        "keywords": ["форматы", "поддержка", "pdf", "размер"]
                    }
                }
            },
            "features": {
                "title": "⚡ Возможности",
                "icon": "⚡",
                "questions": {
                    "dashboard": {
                        "question": "Что такое дашборд?",
                        "answer": """Дашборд - это ваш персональный центр управления:

📊 Статистика по чекам
🏆 Достижения и прогресс
💡 Персональные рекомендации
📈 Анализ активности

Откройте дашборд командой /my_dashboard""",
                        "keywords": ["дашборд", "статистика", "личный кабинет"]
                    },
                    "achievements": {
                        "question": "Что такое достижения?",
                        "answer": """Достижения - это система поощрений за активность:

🏆 Первый чек - загрузите первый чек
🎯 Мастер подлинности - 10 подлинных чеков
⚡ Активный пользователь - 50 чеков
🏢 Строитель компании - создайте компанию
🔍 Контролер качества - 80% подлинных чеков

Просмотрите достижения командой /achievements""",
                        "keywords": ["достижения", "награды", "геймификация"]
                    },
                    "company_management": {
                        "question": "Как управлять компанией?",
                        "answer": """Управление компанией:

👥 Добавление пользователей
⚙️ Настройка параметров
📊 Просмотр статистики
🔐 Управление паролями

Команды:
/change_company - сменить компанию
/create_company - создать новую компанию""",
                        "keywords": ["компания", "управление", "пользователи"]
                    }
                }
            },
            "troubleshooting": {
                "title": "🔧 Решение проблем",
                "icon": "🔧",
                "questions": {
                    "upload_error": {
                        "question": "Ошибка при загрузке файла",
                        "answer": """Возможные причины ошибки:

❌ Файл не PDF формата
❌ Размер файла больше 10 МБ
❌ Файл поврежден или защищен паролем
❌ Проблемы с интернет-соединением

Решение:
✅ Убедитесь, что файл в формате PDF
✅ Проверьте размер файла
✅ Попробуйте загрузить другой файл""",
                        "keywords": ["ошибка", "загрузка", "проблема", "не работает"]
                    },
                    "analysis_timeout": {
                        "question": "Анализ занимает слишком много времени",
                        "answer": """Если анализ затягивается:

⏱️ Обычное время анализа: 10-30 секунд
🔄 При превышении 2 минут - автоматический повтор
📞 При повторных проблемах - обратитесь в поддержку

Возможные причины:
• Сложный PDF с большим количеством изображений
• Временные проблемы с сервером
• Большой размер файла""",
                        "keywords": ["медленно", "долго", "таймаут", "анализ"]
                    },
                    "registration_issues": {
                        "question": "Проблемы с регистрацией",
                        "answer": """Если не можете зарегистрироваться:

✅ Проверьте правильность ввода данных
✅ Убедитесь, что компания существует (при подключении)
✅ Проверьте пароль компании
✅ Попробуйте создать новую компанию

Команды для решения:
/register - начать регистрацию заново
/create_company - создать новую компанию""",
                        "keywords": ["регистрация", "не получается", "ошибка входа"]
                    }
                }
            },
            "admin": {
                "title": "👑 Административные функции",
                "icon": "👑",
                "questions": {
                    "admin_commands": {
                        "question": "Команды администратора",
                        "answer": """Доступные команды администратора:

📊 /admin_stats - статистика системы
👥 /admin_users - управление пользователями
🏢 /admin_companies - управление компаниями
📄 /admin_checks - просмотр всех чеков
🤖 /admin_ml_status - статус ML модели
⚙️ /admin_system_health - здоровье системы
🔄 /admin_restart_ml - перезапуск ML модели""",
                        "keywords": ["админ", "администратор", "команды"]
                    },
                    "labeling": {
                        "question": "Как размечать чеки?",
                        "answer": """Разметка чеков для обучения модели:

1️⃣ Используйте команду /label
2️⃣ Выберите чек для разметки
3️⃣ Укажите правильную оценку подлинности
4️⃣ Модель автоматически переобучится

Это помогает улучшить точность анализа.""",
                        "keywords": ["разметка", "label", "обучение", "модель"]
                    }
                }
            }
        }
        
        self.common_questions = {
            "help": {
                "question": "Помощь",
                "answer": "Используйте команду /help для получения списка всех команд и функций бота.",
                "keywords": ["помощь", "help", "команды"]
            },
            "contact": {
                "question": "Связь с поддержкой",
                "answer": "Для связи с поддержкой используйте команду /help или обратитесь к администратору системы.",
                "keywords": ["поддержка", "связь", "контакт", "администратор"]
            }
        }
    
    def get_faq_categories(self) -> Dict[str, Any]:
        """Получить все категории FAQ."""
        return self.faq_categories
    
    def get_category_questions(self, category_key: str) -> Dict[str, Any]:
        """Получить вопросы из категории."""
        category = self.faq_categories.get(category_key)
        if category:
            return category.get("questions", {})
        return {}
    
    def search_questions(self, query: str) -> List[Dict[str, Any]]:
        """Поиск вопросов по ключевым словам."""
        query = query.lower().strip()
        results = []
        
        # Поиск по всем категориям
        for category_key, category in self.faq_categories.items():
            for question_key, question_data in category["questions"].items():
                # Проверка ключевых слов
                keywords = question_data.get("keywords", [])
                if any(keyword in query for keyword in keywords):
                    results.append({
                        "category": category["title"],
                        "category_key": category_key,
                        "question_key": question_key,
                        "question": question_data["question"],
                        "answer": question_data["answer"]
                    })
        
        # Поиск в общих вопросах
        for question_key, question_data in self.common_questions.items():
            keywords = question_data.get("keywords", [])
            if any(keyword in query for keyword in keywords):
                results.append({
                    "category": "Общие вопросы",
                    "category_key": "common",
                    "question_key": question_key,
                    "question": question_data["question"],
                    "answer": question_data["answer"]
                })
        
        return results[:5]  # Возвращаем максимум 5 результатов
    
    def get_question_answer(self, category_key: str, question_key: str) -> Optional[str]:
        """Получить ответ на конкретный вопрос."""
        if category_key == "common":
            question_data = self.common_questions.get(question_key)
        else:
            category = self.faq_categories.get(category_key)
            if category:
                question_data = category.get("questions", {}).get(question_key)
            else:
                return None
        
        if question_data:
            return question_data.get("answer")
        return None
    
    def create_faq_keyboard(self) -> InlineKeyboardMarkup:
        """Создать клавиатуру с категориями FAQ."""
        keyboard = []
        
        for category_key, category in self.faq_categories.items():
            keyboard.append([
                InlineKeyboardButton(
                    f"{category['icon']} {category['title']}",
                    callback_data=f"faq_category_{category_key}"
                )
            ])
        
        # Добавляем кнопку поиска
        keyboard.append([
            InlineKeyboardButton("🔍 Поиск", callback_data="faq_search")
        ])
        
        return InlineKeyboardMarkup(keyboard)
    
    def create_category_keyboard(self, category_key: str) -> InlineKeyboardMarkup:
        """Создать клавиатуру с вопросами категории."""
        questions = self.get_category_questions(category_key)
        keyboard = []
        
        for question_key, question_data in questions.items():
            keyboard.append([
                InlineKeyboardButton(
                    f"❓ {question_data['question']}",
                    callback_data=f"faq_question_{category_key}_{question_key}"
                )
            ])
        
        # Добавляем кнопку назад
        keyboard.append([
            InlineKeyboardButton("⬅️ Назад к категориям", callback_data="faq_categories")
        ])
        
        return InlineKeyboardMarkup(keyboard)
    
    def create_search_keyboard(self, query: str) -> InlineKeyboardMarkup:
        """Создать клавиатуру с результатами поиска."""
        results = self.search_questions(query)
        keyboard = []
        
        for result in results:
            keyboard.append([
                InlineKeyboardButton(
                    f"❓ {result['question']}",
                    callback_data=f"faq_question_{result['category_key']}_{result['question_key']}"
                )
            ])
        
        if not results:
            keyboard.append([
                InlineKeyboardButton("❌ Ничего не найдено", callback_data="faq_categories")
            ])
        
        # Добавляем кнопку назад
        keyboard.append([
            InlineKeyboardButton("⬅️ Назад к категориям", callback_data="faq_categories")
        ])
        
        return InlineKeyboardMarkup(keyboard)


# Глобальный экземпляр системы FAQ
faq_system = QuickRepliesSystem()


def get_faq_categories() -> Dict[str, Any]:
    """Получить все категории FAQ."""
    return faq_system.get_faq_categories()


def search_faq_questions(query: str) -> List[Dict[str, Any]]:
    """Поиск вопросов FAQ."""
    return faq_system.search_questions(query)


def get_faq_answer(category_key: str, question_key: str) -> Optional[str]:
    """Получить ответ на вопрос FAQ."""
    return faq_system.get_question_answer(category_key, question_key)


def create_faq_keyboard() -> InlineKeyboardMarkup:
    """Создать клавиатуру FAQ."""
    return faq_system.create_faq_keyboard()


def create_category_keyboard(category_key: str) -> InlineKeyboardMarkup:
    """Создать клавиатуру категории FAQ."""
    return faq_system.create_category_keyboard(category_key)


def create_search_keyboard(query: str) -> InlineKeyboardMarkup:
    """Создать клавиатуру результатов поиска FAQ."""
    return faq_system.create_search_keyboard(query)


def format_faq_message(category: str, question: str, answer: str) -> str:
    """Форматировать сообщение FAQ."""
    return f"""**{category}**

**❓ {question}**

{answer}

---
💡 Используйте /faq для возврата к списку вопросов"""
