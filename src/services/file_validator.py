"""File validation service."""
from typing import Optional, BinaryIO
from pathlib import Path
import logging
try:
    import magic
except Exception:  # pragma: no cover - optional system dependency
    magic = None

from src.core.config import settings

logger = logging.getLogger(__name__)


class FileValidator:
    """Сервис для валидации загружаемых файлов."""
    
    # Разрешенные MIME типы
    ALLOWED_MIME_TYPES = {
        'application/pdf',
        'image/png',
        'image/jpeg',
        'image/jpg'
    }
    
    # Разрешенные расширения
    ALLOWED_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg'}
    
    # Максимальный размер файла (из настроек)
    MAX_FILE_SIZE = settings.MAX_UPLOAD_SIZE
    
    def __init__(self):
        """Инициализация валидатора."""
        try:
            self.mime = magic.Magic(mime=True) if magic else None
        except Exception as e:
            logger.warning(f"Could not initialize python-magic: {e}")
            self.mime = None
    
    def validate_file_extension(self, filename: str) -> bool:
        """
        Валидация расширения файла.
        
        Args:
            filename: Имя файла
            
        Returns:
            True если расширение разрешено
        """
        ext = Path(filename).suffix.lower()
        return ext in self.ALLOWED_EXTENSIONS
    
    def validate_file_size(self, file_size: int) -> bool:
        """
        Валидация размера файла.
        
        Args:
            file_size: Размер файла в байтах
            
        Returns:
            True если размер в пределах лимита
        """
        return 0 < file_size <= self.MAX_FILE_SIZE
    
    def validate_mime_type(self, file_path: Path) -> tuple[bool, Optional[str]]:
        """
        Валидация MIME типа файла.
        
        Args:
            file_path: Путь к файлу
            
        Returns:
            Tuple (is_valid, mime_type)
        """
        if not self.mime:
            # Если magic недоступен, пропускаем проверку
            return True, None
        
        try:
            mime_type = self.mime.from_file(str(file_path))
            is_valid = mime_type in self.ALLOWED_MIME_TYPES
            return is_valid, mime_type
        except Exception as e:
            logger.error(f"Error detecting MIME type: {e}")
            return False, None
    
    def validate_file(
        self,
        filename: str,
        file_size: int,
        file_path: Optional[Path] = None
    ) -> tuple[bool, Optional[str]]:
        """
        Полная валидация файла.
        
        Args:
            filename: Имя файла
            file_size: Размер файла
            file_path: Путь к файлу (для проверки MIME)
            
        Returns:
            Tuple (is_valid, error_message)
        """
        # Проверка расширения
        if not self.validate_file_extension(filename):
            return False, f"Invalid file extension. Allowed: {', '.join(self.ALLOWED_EXTENSIONS)}"
        
        # Проверка размера
        if not self.validate_file_size(file_size):
            max_size_mb = self.MAX_FILE_SIZE / (1024 * 1024)
            return False, f"File too large. Maximum size: {max_size_mb:.1f}MB"
        
        # Проверка MIME типа (если путь предоставлен)
        if file_path:
            is_valid_mime, mime_type = self.validate_mime_type(file_path)
            if not is_valid_mime:
                return False, f"Invalid file type: {mime_type}"
        
        return True, None
    
    def sanitize_filename(self, filename: str) -> str:
        """
        Санитизация имени файла.
        
        Args:
            filename: Оригинальное имя файла
            
        Returns:
            Безопасное имя файла
        """
        # Удаление опасных символов
        safe_chars = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.')
        
        # Получение имени и расширения
        path = Path(filename)
        name = path.stem
        ext = path.suffix
        
        # Очистка имени
        safe_name = ''.join(c if c in safe_chars else '_' for c in name)
        
        # Ограничение длины
        if len(safe_name) > 100:
            safe_name = safe_name[:100]
        
        return f"{safe_name}{ext}"

