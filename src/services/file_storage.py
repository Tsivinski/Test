"""File storage service."""
from pathlib import Path
from typing import Optional, BinaryIO
import hashlib
import shutil
import os
from datetime import datetime

from src.core.config import settings


class FileStorageService:
    """Сервис для работы с файловым хранилищем."""
    
    def __init__(self, storage_root: Optional[str] = None):
        """
        Инициализация сервиса.
        
        Args:
            storage_root: Корневая директория хранилища
        """
        self.storage_root = Path(storage_root or settings.UPLOAD_DIR)
        self.documents_dir = self.storage_root / "documents"
        self.thumbnails_dir = self.storage_root / "thumbnails"
        self.temp_dir = self.storage_root / "temp"
        self.quarantine_dir = self.storage_root / "quarantine"
        self.reference_receipts_dir = self.storage_root / "reference_receipts"
        
        # Создание директорий
        for dir_path in [self.documents_dir, self.thumbnails_dir, 
                         self.temp_dir, self.quarantine_dir, self.reference_receipts_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)
    
    def get_document_path(
        self, 
        company_id: int, 
        user_id: int, 
        document_id: str
    ) -> Path:
        """
        Получение пути к директории документа.
        
        Args:
            company_id: ID компании
            user_id: ID пользователя
            document_id: ID документа
            
        Returns:
            Путь к директории документа
        """
        return self.documents_dir / str(company_id) / str(user_id) / document_id
    
    def get_document_file_path(
        self,
        company_id: int,
        user_id: int,
        document_id: str,
        filename: str
    ) -> Path:
        """
        Получение полного пути к файлу документа.
        
        Args:
            company_id: ID компании
            user_id: ID пользователя
            document_id: ID документа
            filename: Имя файла
            
        Returns:
            Полный путь к файлу
        """
        doc_path = self.get_document_path(company_id, user_id, document_id)
        doc_path.mkdir(parents=True, exist_ok=True)
        return doc_path / filename
    
    def get_thumbnail_path(self, document_id: str, filename: str) -> Path:
        """
        Получение пути к thumbnail.
        
        Args:
            document_id: ID документа
            filename: Имя файла thumbnail
            
        Returns:
            Путь к thumbnail
        """
        thumb_dir = self.thumbnails_dir / document_id
        thumb_dir.mkdir(parents=True, exist_ok=True)
        return thumb_dir / filename
    
    def save_file(
        self,
        file: BinaryIO,
        company_id: int,
        user_id: int,
        document_id: str,
        filename: str
    ) -> Path:
        """
        Сохранение файла на диск.
        
        Args:
            file: Файловый объект
            company_id: ID компании
            user_id: ID пользователя
            document_id: ID документа
            filename: Имя файла
            
        Returns:
            Путь к сохраненному файлу
        """
        file_path = self.get_document_file_path(
            company_id, user_id, document_id, filename
        )
        
        with open(file_path, 'wb') as f:
            shutil.copyfileobj(file, f)
        
        return file_path
    
    def calculate_file_hash(self, file_path: Path) -> str:
        """
        Вычисление SHA-256 хеша файла.
        
        Args:
            file_path: Путь к файлу
            
        Returns:
            SHA-256 хеш файла
        """
        sha256_hash = hashlib.sha256()
        
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        
        return sha256_hash.hexdigest()
    
    def move_to_quarantine(
        self,
        file_path: Path,
        reason: str = "unknown"
    ) -> Path:
        """
        Перемещение файла в карантин.
        
        Args:
            file_path: Путь к файлу
            reason: Причина помещения в карантин
            
        Returns:
            Новый путь к файлу в карантине
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        quarantine_filename = f"{timestamp}_{reason}_{file_path.name}"
        quarantine_path = self.quarantine_dir / quarantine_filename
        
        shutil.move(str(file_path), str(quarantine_path))
        
        return quarantine_path
    
    def delete_file(self, file_path: Path) -> bool:
        """
        Удаление файла.
        
        Args:
            file_path: Путь к файлу
            
        Returns:
            True если файл удален
        """
        try:
            if file_path.exists():
                file_path.unlink()
                return True
            return False
        except Exception:
            return False
    
    def delete_document_directory(
        self,
        company_id: int,
        user_id: int,
        document_id: str
    ) -> bool:
        """
        Удаление всей директории документа.
        
        Args:
            company_id: ID компании
            user_id: ID пользователя
            document_id: ID документа
            
        Returns:
            True если директория удалена
        """
        doc_path = self.get_document_path(company_id, user_id, document_id)
        
        try:
            if doc_path.exists():
                shutil.rmtree(doc_path)
                return True
            return False
        except Exception:
            return False
    
    def get_file_size(self, file_path: Path) -> int:
        """
        Получение размера файла.
        
        Args:
            file_path: Путь к файлу
            
        Returns:
            Размер файла в байтах
        """
        return file_path.stat().st_size if file_path.exists() else 0

    def get_reference_template_dir(self, template_id: int) -> Path:
        """Директория файлов эталона (относительно storage_root)."""
        d = self.reference_receipts_dir / str(int(template_id))
        d.mkdir(parents=True, exist_ok=True)
        return d

    def reference_template_storage_key(self, template_id: int) -> str:
        """Ключ внутри storage_root (как в БД)."""
        return f"reference_receipts/{int(template_id)}/source.pdf"

    def get_reference_template_pdf_path(self, template_id: int) -> Path:
        return self.get_reference_template_dir(template_id) / "source.pdf"

