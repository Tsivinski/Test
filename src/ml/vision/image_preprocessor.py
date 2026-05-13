"""
Предобработка изображений для Vision AI
"""

import io
import logging
from pathlib import Path
from typing import Optional, Tuple

import cv2
import fitz  # PyMuPDF
import numpy as np
import torch
from PIL import Image
from torchvision import transforms

logger = logging.getLogger(__name__)


def preprocess_pdf_page(
    pdf_path: str,
    page_num: int = 0,
    dpi: int = 300,
    target_size: Tuple[int, int] = (512, 512)
) -> Optional[torch.Tensor]:
    """
    Конвертирует страницу PDF в предобработанное изображение
    
    Args:
        pdf_path: Путь к PDF файлу
        page_num: Номер страницы (начиная с 0)
        dpi: Разрешение для конвертации
        target_size: Целевой размер изображения (width, height)
    
    Returns:
        Предобработанный тензор изображения или None при ошибке
    """
    try:
        # Открываем PDF
        doc = fitz.open(pdf_path)
        if page_num >= len(doc):
            logger.warning(f"Page {page_num} not found in PDF {pdf_path}")
            doc.close()
            return None
        
        # Получаем страницу
        page = doc[page_num]
        
        # Конвертируем в изображение с заданным DPI
        mat = fitz.Matrix(dpi / 72, dpi / 72)  # 72 - стандартный DPI PDF
        pix = page.get_pixmap(matrix=mat)
        
        # Конвертируем в PIL Image
        img_data = pix.tobytes("png")
        img = Image.open(io.BytesIO(img_data))
        
        doc.close()
        
        # Предобрабатываем изображение
        return preprocess_image(img, target_size)
        
    except Exception as e:
        logger.error(f"Error preprocessing PDF page: {e}")
        return None


def preprocess_image(
    image: Image.Image,
    target_size: Tuple[int, int] = (512, 512),
    enhance_quality: bool = True
) -> torch.Tensor:
    """
    Предобрабатывает изображение для Vision AI
    
    Args:
        image: PIL Image
        target_size: Целевой размер (width, height)
        enhance_quality: Улучшать ли качество изображения
    
    Returns:
        Предобработанный тензор
    """
    # Конвертируем в RGB если нужно
    if image.mode != 'RGB':
        image = image.convert('RGB')
    
    # Улучшение качества
    if enhance_quality:
        image = enhance_image_quality(image)
    
    # Resize с сохранением пропорций
    image = resize_with_padding(image, target_size)
    
    # Трансформации для модели
    transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(
            mean=[0.485, 0.456, 0.406],
            std=[0.229, 0.224, 0.225]
        )
    ])
    
    return transform(image).unsqueeze(0)  # Добавляем batch dimension


def enhance_image_quality(image: Image.Image) -> Image.Image:
    """
    Улучшает качество изображения (контраст, резкость)
    
    Args:
        image: PIL Image
    
    Returns:
        Улучшенное изображение
    """
    # Конвертируем в numpy array
    img_array = np.array(image)
    
    # Улучшаем контраст
    img_array = cv2.convertScaleAbs(img_array, alpha=1.2, beta=10)
    
    # Улучшаем резкость
    kernel = np.array([[-1, -1, -1],
                       [-1,  9, -1],
                       [-1, -1, -1]])
    img_array = cv2.filter2D(img_array, -1, kernel)
    
    # Конвертируем обратно в PIL Image
    return Image.fromarray(img_array)


def resize_with_padding(
    image: Image.Image,
    target_size: Tuple[int, int]
) -> Image.Image:
    """
    Изменяет размер изображения с сохранением пропорций и добавлением padding
    
    Args:
        image: PIL Image
        target_size: Целевой размер (width, height)
    
    Returns:
        Изображение нужного размера
    """
    target_width, target_height = target_size
    original_width, original_height = image.size
    
    # Вычисляем масштаб
    scale = min(target_width / original_width, target_height / original_height)
    
    # Новый размер с сохранением пропорций
    new_width = int(original_width * scale)
    new_height = int(original_height * scale)
    
    # Resize
    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
    
    # Создаем новое изображение с padding
    new_image = Image.new('RGB', target_size, (255, 255, 255))
    
    # Вычисляем позицию для центрирования
    paste_x = (target_width - new_width) // 2
    paste_y = (target_height - new_height) // 2
    
    # Вставляем изображение
    new_image.paste(image, (paste_x, paste_y))
    
    return new_image


def letterbox_inset(
    original_width: int, original_height: int, target_width: int, target_height: int
) -> tuple[int, int, int, int]:
    """
    Параметры вставки изображения в холст target_* (как в resize_with_padding).
    Возвращает: new_width, new_height, paste_x, paste_y.
    """
    scale = min(target_width / original_width, target_height / original_height)
    new_width = int(original_width * scale)
    new_height = int(original_height * scale)
    paste_x = (target_width - new_width) // 2
    paste_y = (target_height - new_height) // 2
    return new_width, new_height, paste_x, paste_y


def remap_rgba_attention_canvas_to_page(
    canvas_rgba: np.ndarray,
    original_width: int,
    original_height: int,
) -> np.ndarray:
    """
    Обратный letterbox: RGBA на квадратном холсте (например 512×512) -> полный кадр страницы WxH.
    """
    ch, cw = canvas_rgba.shape[:2]
    nw, nh, px, py = letterbox_inset(original_width, original_height, cw, ch)
    crop = canvas_rgba[py : py + nh, px : px + nw]
    if crop.size == 0:
        return canvas_rgba
    return cv2.resize(crop, (original_width, original_height), interpolation=cv2.INTER_CUBIC)


def get_augmentation_transforms(is_training: bool = True):
    """
    Получает трансформации для аугментации данных
    
    Args:
        is_training: Если True, применяются аугментации
    
    Returns:
        Compose трансформаций
    """
    if is_training:
        return transforms.Compose([
            transforms.RandomRotation(degrees=5),
            transforms.ColorJitter(brightness=0.2, contrast=0.2),
            transforms.RandomAffine(degrees=0, translate=(0.05, 0.05)),
        ])
    else:
        return transforms.Compose([])  # Без аугментации для валидации/теста

