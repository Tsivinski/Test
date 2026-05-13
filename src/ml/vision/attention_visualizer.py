"""
Визуализация attention maps для объяснения решений Vision AI
"""

import logging

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

# Согласовано с src.verification.pipeline для альфы маски (без циклических импортов).
_OVERLAY_ALPHA_GAMMA = 0.72
_OVERLAY_ALPHA_MAX = 200.0


def generate_attention_heatmap(
    image: np.ndarray,
    attention_weights: np.ndarray,
    method: str = 'gradcam'
) -> np.ndarray:
    """
    Генерирует heatmap на основе attention weights
    
    Args:
        image: Исходное изображение (RGB)
        attention_weights: Attention weights от модели (может быть разных размеров)
        method: Метод визуализации ('gradcam', 'simple', 'weighted')
    
    Returns:
        Heatmap маска (H×W×4, RGBA): цвет JET + alpha от салентности, без наложения на фото.
    """
    if method == 'gradcam':
        return generate_gradcam_heatmap(image, attention_weights)
    elif method == 'weighted':
        return generate_weighted_heatmap(image, attention_weights)
    else:
        return generate_simple_heatmap(image, attention_weights)


def generate_simple_heatmap(
    image: np.ndarray,
    attention_weights: np.ndarray
) -> np.ndarray:
    """
    Простая визуализация attention weights
    
    Args:
        image: Исходное изображение
        attention_weights: Attention weights (2D массив)
    
    Returns:
        Heatmap изображение
    """
    # Нормализуем attention weights
    if attention_weights.max() > attention_weights.min():
        attention_norm = (attention_weights - attention_weights.min()) / (
            attention_weights.max() - attention_weights.min()
        )
    else:
        attention_norm = attention_weights
    
    # Resize attention weights до размера изображения
    h, w = image.shape[:2]
    attention_resized = cv2.resize(
        attention_norm,
        (w, h),
        interpolation=cv2.INTER_LINEAR
    )
    
    # Применяем colormap
    heatmap_bgr = cv2.applyColorMap(
        (attention_resized * 255).astype(np.uint8),
        cv2.COLORMAP_JET
    )
    heatmap_rgb = cv2.cvtColor(heatmap_bgr, cv2.COLOR_BGR2RGB)
    s = np.clip(attention_resized.astype(np.float32), 0.0, 1.0)
    a = (np.power(s, _OVERLAY_ALPHA_GAMMA) * _OVERLAY_ALPHA_MAX).astype(np.uint8)
    return np.dstack([heatmap_rgb, a])


def generate_weighted_heatmap(
    image: np.ndarray,
    attention_weights: np.ndarray
) -> np.ndarray:
    """
    Взвешенная визуализация с учетом интенсивности
    
    Args:
        image: Исходное изображение
        attention_weights: Attention weights
    
    Returns:
        Heatmap изображение
    """
    # Нормализуем
    if attention_weights.max() > attention_weights.min():
        attention_norm = (attention_weights - attention_weights.min()) / (
            attention_weights.max() - attention_weights.min()
        )
    else:
        attention_norm = attention_weights
    
    # Resize
    h, w = image.shape[:2]
    attention_resized = cv2.resize(
        attention_norm,
        (w, h),
        interpolation=cv2.INTER_CUBIC
    )
    
    # Создаем маску для высоких значений attention
    threshold = 0.7
    mask = attention_resized > threshold
    
    # Применяем colormap
    heatmap_bgr = cv2.applyColorMap(
        (attention_resized * 255).astype(np.uint8),
        cv2.COLORMAP_HOT
    )
    heatmap_rgb = cv2.cvtColor(heatmap_bgr, cv2.COLOR_BGR2RGB)
    s = np.clip(attention_resized.astype(np.float32), 0.0, 1.0)
    s = np.where(mask, np.maximum(s, 0.35), s * 0.25)
    a = (np.power(s, _OVERLAY_ALPHA_GAMMA) * _OVERLAY_ALPHA_MAX).astype(np.uint8)
    return np.dstack([heatmap_rgb, a])


def generate_gradcam_heatmap(
    image: np.ndarray,
    attention_weights: np.ndarray
) -> np.ndarray:
    """
    GradCAM-style визуализация
    
    Args:
        image: Исходное изображение
        attention_weights: Attention weights
    
    Returns:
        RGBA маска (без «запекания» исходного изображения)
    """
    # Нормализуем и применяем ReLU (только положительные значения)
    attention_norm = np.maximum(attention_weights, 0)
    if attention_norm.max() > 0:
        attention_norm = attention_norm / attention_norm.max()
    
    # Resize
    h, w = image.shape[:2]
    attention_resized = cv2.resize(
        attention_norm,
        (w, h),
        interpolation=cv2.INTER_CUBIC
    )
    
    # Применяем Gaussian blur для сглаживания
    attention_blurred = cv2.GaussianBlur(attention_resized, (21, 21), 0)
    
    # Нормализуем снова после blur
    if attention_blurred.max() > 0:
        attention_blurred = attention_blurred / attention_blurred.max()
    
    # Применяем colormap
    heatmap = cv2.applyColorMap(
        (attention_blurred * 255).astype(np.uint8),
        cv2.COLORMAP_JET
    )
    heatmap_rgb = cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB)
    s = np.clip(attention_blurred.astype(np.float32), 0.0, 1.0)
    a = (np.power(s, _OVERLAY_ALPHA_GAMMA) * _OVERLAY_ALPHA_MAX).astype(np.uint8)
    return np.dstack([heatmap_rgb, a])


def generate_anomaly_heatmap(
    image: np.ndarray,
    anomaly_regions: list,
    anomaly_scores: list
) -> np.ndarray:
    """
    Генерирует heatmap для аномальных областей
    
    Args:
        image: Исходное изображение
        anomaly_regions: Список координат аномальных областей [(x1, y1, x2, y2), ...]
        anomaly_scores: Список scores для каждой области
    
    Returns:
        Heatmap изображение с выделенными аномалиями
    """
    result = image.copy()
    h, w = image.shape[:2]
    
    # Создаем маску для аномальных областей
    mask = np.zeros((h, w), dtype=np.float32)
    
    for region, score in zip(anomaly_regions, anomaly_scores):
        x1, y1, x2, y2 = region
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        
        # Добавляем score в маску
        mask[y1:y2, x1:x2] = np.maximum(mask[y1:y2, x1:x2], score)
    
    # Нормализуем
    if mask.max() > 0:
        mask = mask / mask.max()
    
    # Применяем colormap
    heatmap = cv2.applyColorMap(
        (mask * 255).astype(np.uint8),
        cv2.COLORMAP_RED
    )
    heatmap = cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB)
    
    # Наложение
    overlay = cv2.addWeighted(result, 0.6, heatmap, 0.4, 0)
    
    # Рисуем границы аномальных областей
    for region, score in zip(anomaly_regions, anomaly_scores):
        x1, y1, x2, y2 = region
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        
        # Цвет зависит от score
        color_intensity = int(255 * score)
        color = (255, 0, 0) if score > 0.7 else (255, 165, 0) if score > 0.4 else (255, 255, 0)
        
        cv2.rectangle(overlay, (x1, y1), (x2, y2), color, 2)
    
    return overlay


def save_heatmap(
    heatmap: np.ndarray,
    output_path: str,
    format: str = 'PNG'
) -> bool:
    """
    Сохраняет heatmap в файл
    
    Args:
        heatmap: Heatmap изображение
        output_path: Путь для сохранения
        format: Формат файла
    
    Returns:
        True если успешно
    """
    try:
        mode = "RGBA" if heatmap.ndim == 3 and heatmap.shape[2] == 4 else "RGB"
        img = Image.fromarray(heatmap.astype(np.uint8), mode=mode)
        img.save(output_path, format=format)
        return True
    except Exception as e:
        logger.error(f"Error saving heatmap: {e}")
        return False


def create_comparison_image(
    original: np.ndarray,
    heatmap: np.ndarray,
    side_by_side: bool = True
) -> np.ndarray:
    """
    Создает изображение сравнения оригинала и heatmap
    
    Args:
        original: Исходное изображение
        heatmap: Heatmap изображение
        side_by_side: Если True, размещает рядом, иначе накладывает
    
    Returns:
        Изображение сравнения
    """
    if side_by_side:
        # Размещаем рядом
        h, w = original.shape[:2]
        comparison = np.zeros((h, w * 2, 3), dtype=np.uint8)
        comparison[:, :w] = original
        if heatmap.ndim == 3 and heatmap.shape[2] == 4:
            hm = heatmap[..., :3].astype(np.float32)
            a = (heatmap[..., 3].astype(np.float32) / 255.0)[..., None]
            bg = np.full((h, w, 3), 255.0, dtype=np.float32)
            right = bg * (1.0 - a * 0.9) + hm * (a * 0.9)
            comparison[:, w:] = np.clip(right, 0.0, 255.0).astype(np.uint8)
        else:
            comparison[:, w:] = heatmap
        
        # Добавляем разделитель
        comparison[:, w-2:w+2] = [255, 255, 255]
        
        return comparison
    else:
        if heatmap.ndim == 3 and heatmap.shape[2] == 4:
            hm = heatmap[..., :3].astype(np.float32)
            a = (heatmap[..., 3].astype(np.float32) / 255.0)[..., None]
            base = original.astype(np.float32)
            out = base * (1.0 - a * 0.55) + hm * (a * 0.55)
            return np.clip(out, 0.0, 255.0).astype(np.uint8)
        return cv2.addWeighted(original, 0.5, heatmap, 0.5, 0)

