"""
Progress indicators for bot UI
"""

import logging
import time
from typing import Optional, Dict, Any
from telegram import Bot, Update
from telegram.error import TelegramError

logger = logging.getLogger(__name__)


class ProgressIndicator:
    """Класс для отображения прогресса обработки"""
    
    def __init__(self, bot: Bot, chat_id: int):
        """
        Инициализация индикатора прогресса
        
        Args:
            bot: Экземпляр Telegram бота
            chat_id: ID чата для отправки сообщений
        """
        self.bot = bot
        self.chat_id = chat_id
        self.message_id: Optional[int] = None
        self.start_time = time.time()
        
    def start(self, initial_message: str = "🔄 Начинаю обработку...") -> bool:
        """
        Запуск индикатора прогресса
        
        Args:
            initial_message: Начальное сообщение
            
        Returns:
            bool: True если сообщение отправлено
        """
        try:
            message = self.bot.send_message(
                chat_id=self.chat_id,
                text=initial_message
            )
            self.message_id = message.message_id
            logger.debug(f"Progress indicator started for chat {self.chat_id}")
            return True
        except TelegramError as e:
            logger.error(f"Failed to start progress indicator: {e}")
            return False
    
    def update(self, stage: str, progress: int, message: str) -> bool:
        """
        Обновление прогресса
        
        Args:
            stage: Текущий этап обработки
            progress: Процент выполнения (0-100)
            message: Сообщение о текущем действии
            
        Returns:
            bool: True если сообщение обновлено
        """
        if not self.message_id:
            logger.warning("Progress indicator not started")
            return False
        
        try:
            # Формируем прогресс-бар
            progress_bar = self._create_progress_bar(progress)
            
            # Формируем сообщение
            elapsed_time = time.time() - self.start_time
            text = f"""
{self._get_stage_emoji(stage)} {message}

{progress_bar} {progress}%

⏱️ Время: {elapsed_time:.1f}с
            """.strip()
            
            # Обновляем сообщение
            self.bot.edit_message_text(
                chat_id=self.chat_id,
                message_id=self.message_id,
                text=text
            )
            
            logger.debug(f"Progress updated: {stage} - {progress}%")
            return True
            
        except TelegramError as e:
            logger.error(f"Failed to update progress indicator: {e}")
            return False
    
    def complete(self, success: bool = True, final_message: str = None) -> bool:
        """
        Завершение индикатора прогресса
        
        Args:
            success: True если обработка успешна
            final_message: Финальное сообщение
            
        Returns:
            bool: True если сообщение обновлено
        """
        if not self.message_id:
            logger.warning("Progress indicator not started")
            return False
        
        try:
            elapsed_time = time.time() - self.start_time
            
            if success:
                emoji = "✅"
                status = "Завершено"
            else:
                emoji = "❌"
                status = "Ошибка"
            
            if final_message:
                text = f"{emoji} {final_message}"
            else:
                text = f"{emoji} {status} за {elapsed_time:.1f}с"
            
            # Обновляем сообщение
            self.bot.edit_message_text(
                chat_id=self.chat_id,
                message_id=self.message_id,
                text=text
            )
            
            logger.debug(f"Progress indicator completed: {status}")
            return True
            
        except TelegramError as e:
            logger.error(f"Failed to complete progress indicator: {e}")
            return False
    
    def _create_progress_bar(self, progress: int, width: int = 20) -> str:
        """
        Создание визуального прогресс-бара
        
        Args:
            progress: Процент выполнения (0-100)
            width: Ширина прогресс-бара
            
        Returns:
            str: Строка с прогресс-баром
        """
        filled = int((progress / 100) * width)
        empty = width - filled
        
        bar = "█" * filled + "░" * empty
        return f"[{bar}]"
    
    def _get_stage_emoji(self, stage: str) -> str:
        """
        Получение emoji для этапа обработки
        
        Args:
            stage: Название этапа
            
        Returns:
            str: Emoji для этапа
        """
        stage_emojis = {
            'loading': '📄',
            'extracting': '🔤',
            'analyzing': '🧠',
            'saving': '💾',
            'completed': '✅',
            'error': '❌',
            'fallback': '⚠️',
            'processing': '⚙️'
        }
        
        return stage_emojis.get(stage, '🔄')


class MultiStageProgress:
    """Многоэтапный индикатор прогресса"""
    
    def __init__(self, bot: Bot, chat_id: int, stages: list):
        """
        Инициализация многоэтапного прогресса
        
        Args:
            bot: Экземпляр Telegram бота
            chat_id: ID чата
            stages: Список этапов обработки
        """
        self.bot = bot
        self.chat_id = chat_id
        self.stages = stages
        self.current_stage = 0
        self.progress_indicator = ProgressIndicator(bot, chat_id)
        
    def start(self) -> bool:
        """Запуск многоэтапного прогресса"""
        return self.progress_indicator.start("🔄 Начинаю многоэтапную обработку...")
    
    def next_stage(self, stage_name: str = None) -> bool:
        """
        Переход к следующему этапу
        
        Args:
            stage_name: Название этапа (если не указано, берется из списка)
            
        Returns:
            bool: True если этап обновлен
        """
        if self.current_stage >= len(self.stages):
            logger.warning("All stages completed")
            return False
        
        if stage_name:
            stage = stage_name
        else:
            stage = self.stages[self.current_stage]
        
        progress = int((self.current_stage / len(self.stages)) * 100)
        
        success = self.progress_indicator.update(
            stage=stage,
            progress=progress,
            message=f"Этап {self.current_stage + 1}/{len(self.stages)}: {stage}"
        )
        
        if success:
            self.current_stage += 1
        
        return success
    
    def complete(self, success: bool = True, final_message: str = None) -> bool:
        """Завершение многоэтапного прогресса"""
        return self.progress_indicator.complete(success, final_message)


class PDFProcessingProgress:
    """Специализированный индикатор для обработки PDF"""
    
    STAGES = {
        "upload": {
            "text": "📤 Загрузка файла",
            "emoji": "📤",
            "description": "Получение и проверка файла"
        },
        "extract": {
            "text": "🔍 Извлечение данных",
            "emoji": "🔍", 
            "description": "Анализ текста и структуры PDF"
        },
        "analyze": {
            "text": "🧠 Анализ ИИ",
            "emoji": "🧠",
            "description": "Проверка подлинности с помощью ML"
        },
        "verify": {
            "text": "✅ Проверка подлинности",
            "emoji": "✅",
            "description": "Финальная верификация результата"
        },
        "save": {
            "text": "💾 Сохранение результата",
            "emoji": "💾",
            "description": "Сохранение в базу данных"
        },
        "complete": {
            "text": "🎉 Готово!",
            "emoji": "🎉",
            "description": "Анализ завершен успешно"
        }
    }
    
    def __init__(self, bot: Bot, chat_id: int):
        """
        Инициализация прогресса обработки PDF
        
        Args:
            bot: Экземпляр Telegram бота
            chat_id: ID чата
        """
        self.bot = bot
        self.chat_id = chat_id
        self.stage_order = ["upload", "extract", "analyze", "verify", "save", "complete"]
        self.current_stage_index = 0
        self.progress_indicator = ProgressIndicator(bot, chat_id)
        
    def start_processing(self) -> bool:
        """Начало обработки PDF"""
        return self.progress_indicator.start("🔄 Начинаю обработку PDF...")
    
    def update_stage(self, stage_key: str, progress: float = None, additional_info: str = "") -> bool:
        """
        Обновление этапа обработки.
        
        Args:
            stage_key: Ключ этапа из STAGES
            progress: Процент выполнения (0.0-1.0)
            additional_info: Дополнительная информация
            
        Returns:
            bool: True если обновление успешно
        """
        if stage_key not in self.STAGES:
            logger.warning(f"Unknown stage key: {stage_key}")
            return False
        
        stage_info = self.STAGES[stage_key]
        
        # Вычисляем общий прогресс
        stage_index = self.stage_order.index(stage_key)
        if progress is None:
            # Автоматический прогресс на основе позиции этапа
            progress = (stage_index + 1) / len(self.stage_order)
        
        # Обновляем текущий этап
        self.current_stage_index = stage_index
        
        # Создаем сообщение с прогрессом
        message = self._create_progress_message(stage_key, progress, additional_info)
        
        try:
            self.progress_indicator.bot.edit_message_text(
                chat_id=self.chat_id,
                message_id=self.progress_indicator.message_id,
                text=message,
                parse_mode='Markdown'
            )
            return True
        except Exception as e:
            logger.error(f"Failed to update progress: {e}")
            return False
    
    def file_loaded(self, additional_info: str = "") -> bool:
        """Файл загружен"""
        return self.update_stage("upload", additional_info=additional_info)
    
    def text_extracted(self, additional_info: str = "") -> bool:
        """Текст извлечен"""
        return self.update_stage("extract", additional_info=additional_info)
    
    def ai_analysis(self, additional_info: str = "") -> bool:
        """Анализ ИИ"""
        return self.update_stage("analyze", additional_info=additional_info)
    
    def verify_result(self, additional_info: str = "") -> bool:
        """Проверка результата"""
        return self.update_stage("verify", additional_info=additional_info)
    
    def saving_result(self, additional_info: str = "") -> bool:
        """Сохранение результата"""
        return self.update_stage("save", additional_info=additional_info)
    
    def complete_processing(self, success: bool = True, result_message: str = None) -> bool:
        """Завершение обработки"""
        if success:
            final_message = "✅ Обработка PDF завершена успешно!"
        else:
            final_message = "❌ Ошибка при обработке PDF"
        
        if result_message:
            final_message = result_message
        
        return self.progress_indicator.complete(success, final_message)
    
    def _create_progress_message(self, stage_key: str, progress: float, additional_info: str = "") -> str:
        """
        Создание сообщения с прогрессом.
        
        Args:
            stage_key: Ключ этапа
            progress: Прогресс (0.0-1.0)
            additional_info: Дополнительная информация
            
        Returns:
            str: Форматированное сообщение
        """
        stage_info = self.STAGES[stage_key]
        bar_length = 20
        filled = int(progress * bar_length)
        bar = "█" * filled + "░" * (bar_length - filled)
        
        message = f"""
{stage_info['emoji']} **{stage_info['text']}**

{bar} {int(progress * 100)}%

📝 {stage_info['description']}
        """.strip()
        
        if additional_info:
            message += f"\n\n💡 {additional_info}"
        
        return message


def create_pdf_progress_indicator(bot: Bot, chat_id: int) -> PDFProcessingProgress:
    """
    Создание индикатора прогресса для обработки PDF
    
    Args:
        bot: Экземпляр Telegram бота
        chat_id: ID чата
        
    Returns:
        PDFProcessingProgress: Индикатор прогресса
    """
    return PDFProcessingProgress(bot, chat_id)


def update_progress_from_celery_task(task_result: Dict[str, Any], progress_indicator: ProgressIndicator) -> bool:
    """
    Обновление прогресса на основе результата Celery задачи
    
    Args:
        task_result: Результат задачи Celery
        progress_indicator: Индикатор прогресса
        
    Returns:
        bool: True если прогресс обновлен
    """
    try:
        if 'meta' in task_result:
            meta = task_result['meta']
            stage = meta.get('stage', 'processing')
            progress = meta.get('progress', 0)
            message = meta.get('message', 'Обработка...')
            
            return progress_indicator.update(stage, progress, message)
        
        return False
        
    except Exception as e:
        logger.error(f"Failed to update progress from Celery task: {e}")
        return False


def create_progress_message(stage: str, progress: float, additional_info: str = "") -> str:
    """
    Создание сообщения с прогрессом.
    
    Args:
        stage: Этап обработки
        progress: Прогресс (0.0-1.0)
        additional_info: Дополнительная информация
        
    Returns:
        str: Форматированное сообщение
    """
    # Этапы обработки
    stages = {
        "upload": {
            "text": "📤 Загрузка файла",
            "emoji": "📤",
            "description": "Получение и проверка файла"
        },
        "extract": {
            "text": "🔍 Извлечение данных",
            "emoji": "🔍", 
            "description": "Анализ текста и структуры PDF"
        },
        "analyze": {
            "text": "🧠 Анализ ИИ",
            "emoji": "🧠",
            "description": "Проверка подлинности с помощью ML"
        },
        "verify": {
            "text": "✅ Проверка подлинности",
            "emoji": "✅",
            "description": "Финальная верификация результата"
        },
        "save": {
            "text": "💾 Сохранение результата",
            "emoji": "💾",
            "description": "Сохранение в базу данных"
        },
        "complete": {
            "text": "🎉 Готово!",
            "emoji": "🎉",
            "description": "Анализ завершен успешно"
        }
    }
    
    stage_info = stages.get(stage, {
        "text": "🔄 Обработка",
        "emoji": "🔄",
        "description": "Выполняется обработка"
    })
    
    bar_length = 20
    filled = int(progress * bar_length)
    bar = "█" * filled + "░" * (bar_length - filled)
    
    message = f"""
{stage_info['emoji']} **{stage_info['text']}**

{bar} {int(progress * 100)}%

📝 {stage_info['description']}
    """.strip()
    
    if additional_info:
        message += f"\n\n💡 {additional_info}"
    
    return message
