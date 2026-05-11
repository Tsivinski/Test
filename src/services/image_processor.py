"""Image processing service."""
from pathlib import Path
from typing import Optional, Tuple
import logging

from PIL import Image, ImageEnhance, ImageOps

logger = logging.getLogger(__name__)


class ImageProcessor:
    """Сервис для обработки изображений."""
    
    def __init__(self):
        """Инициализация процессора."""
        pass
    
    def create_thumbnail(
        self,
        image_path: Path,
        output_path: Path,
        size: Tuple[int, int] = (200, 200),
        quality: int = 85
    ) -> Optional[Path]:
        """
        Создание thumbnail изображения.
        
        Args:
            image_path: Путь к исходному изображению
            output_path: Путь для сохранения thumbnail
            size: Размер thumbnail (ширина, высота)
            quality: Качество JPEG (1-100)
            
        Returns:
            Путь к созданному thumbnail или None
        """
        try:
            with Image.open(image_path) as img:
                # Конвертация в RGB если нужно
                if img.mode in ('RGBA', 'LA', 'P'):
                    img = img.convert('RGB')
                
                # Создание thumbnail с сохранением пропорций
                img.thumbnail(size, Image.Resampling.LANCZOS)
                
                # Создание директории если нужно
                output_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Сохранение
                img.save(output_path, 'JPEG', quality=quality, optimize=True)
                
                logger.info(f"Created thumbnail: {output_path}")
                
                return output_path
                
        except Exception as e:
            logger.error(f"Error creating thumbnail: {e}")
            return None
    
    def enhance_image(
        self,
        image_path: Path,
        output_path: Optional[Path] = None,
        contrast: float = 1.2,
        sharpness: float = 1.1,
        brightness: float = 1.0
    ) -> Optional[Path]:
        """
        Улучшение изображения (контраст, резкость, яркость).
        
        Args:
            image_path: Путь к исходному изображению
            output_path: Путь для сохранения (если None, заменяет оригинал)
            contrast: Коэффициент контраста (1.0 = без изменений)
            sharpness: Коэффициент резкости (1.0 = без изменений)
            brightness: Коэффициент яркости (1.0 = без изменений)
            
        Returns:
            Путь к обработанному изображению или None
        """
        try:
            with Image.open(image_path) as img:
                # Конвертация в RGB если нужно
                if img.mode in ('RGBA', 'LA', 'P'):
                    img = img.convert('RGB')
                
                # Применение улучшений
                if contrast != 1.0:
                    enhancer = ImageEnhance.Contrast(img)
                    img = enhancer.enhance(contrast)
                
                if sharpness != 1.0:
                    enhancer = ImageEnhance.Sharpness(img)
                    img = enhancer.enhance(sharpness)
                
                if brightness != 1.0:
                    enhancer = ImageEnhance.Brightness(img)
                    img = enhancer.enhance(brightness)
                
                # Сохранение
                save_path = output_path or image_path
                img.save(save_path, quality=95, optimize=True)
                
                logger.info(f"Enhanced image: {save_path}")
                
                return save_path
                
        except Exception as e:
            logger.error(f"Error enhancing image: {e}")
            return None
    
    def convert_to_grayscale(
        self,
        image_path: Path,
        output_path: Optional[Path] = None
    ) -> Optional[Path]:
        """
        Конвертация изображения в grayscale.
        
        Args:
            image_path: Путь к исходному изображению
            output_path: Путь для сохранения
            
        Returns:
            Путь к обработанному изображению или None
        """
        try:
            with Image.open(image_path) as img:
                grayscale = ImageOps.grayscale(img)
                
                save_path = output_path or image_path
                grayscale.save(save_path)
                
                logger.info(f"Converted to grayscale: {save_path}")
                
                return save_path
                
        except Exception as e:
            logger.error(f"Error converting to grayscale: {e}")
            return None
    
    def resize_image(
        self,
        image_path: Path,
        output_path: Optional[Path],
        width: Optional[int] = None,
        height: Optional[int] = None,
        maintain_aspect: bool = True
    ) -> Optional[Path]:
        """
        Изменение размера изображения.
        
        Args:
            image_path: Путь к исходному изображению
            output_path: Путь для сохранения
            width: Новая ширина
            height: Новая высота
            maintain_aspect: Сохранять пропорции
            
        Returns:
            Путь к измененному изображению или None
        """
        try:
            with Image.open(image_path) as img:
                if maintain_aspect:
                    img.thumbnail((width or img.width, height or img.height), 
                                Image.Resampling.LANCZOS)
                else:
                    img = img.resize((width or img.width, height or img.height), 
                                   Image.Resampling.LANCZOS)
                
                save_path = output_path or image_path
                img.save(save_path, quality=95, optimize=True)
                
                logger.info(f"Resized image: {save_path}")
                
                return save_path
                
        except Exception as e:
            logger.error(f"Error resizing image: {e}")
            return None
    
    def get_image_info(self, image_path: Path) -> dict:
        """
        Получение информации об изображении.
        
        Args:
            image_path: Путь к изображению
            
        Returns:
            Словарь с информацией об изображении
        """
        try:
            with Image.open(image_path) as img:
                return {
                    "format": img.format,
                    "mode": img.mode,
                    "size": img.size,
                    "width": img.width,
                    "height": img.height,
                    "file_size": image_path.stat().st_size
                }
        except Exception as e:
            logger.error(f"Error getting image info: {e}")
            return {}

