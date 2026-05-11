"""
Детектор аномалий в изображениях чеков
"""

import logging
from typing import Dict, List, Tuple

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

# Типы аномалий
ANOMALY_TYPES = {
    'font_anomalies': 0,
    'color_anomalies': 1,
    'layout_anomalies': 2,
    'manipulation_anomalies': 3
}


def detect_anomalies(
    image: np.ndarray,
    features: Dict[str, float] = None
) -> Dict[str, any]:
    """
    Детектирует аномалии в изображении чека
    
    Args:
        image: Изображение в формате numpy array (RGB)
        features: Предвычисленные визуальные признаки (опционально)
    
    Returns:
        Словарь с результатами детекции аномалий
    """
    if features is None:
        from src.ml.vision.feature_extractor import extract_visual_features
        features = extract_visual_features(image)
    
    anomalies = {
        'font_anomalies': detect_font_anomalies(image, features),
        'color_anomalies': detect_color_anomalies(image, features),
        'layout_anomalies': detect_layout_anomalies(image, features),
        'manipulation_anomalies': detect_manipulation_anomalies(image, features),
        'total_anomaly_score': 0.0,
        'anomaly_regions': []
    }
    
    # Вычисляем общий score аномалий
    anomaly_scores = [
        anomalies['font_anomalies']['score'],
        anomalies['color_anomalies']['score'],
        anomalies['layout_anomalies']['score'],
        anomalies['manipulation_anomalies']['score']
    ]
    anomalies['total_anomaly_score'] = float(np.mean(anomaly_scores))
    
    return anomalies


def detect_font_anomalies(
    image: np.ndarray,
    features: Dict[str, float]
) -> Dict[str, any]:
    """
    Детектирует аномалии в шрифтах
    
    Returns:
        Словарь с информацией об аномалиях шрифтов
    """
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    
    # Детекция несоответствий в размерах шрифтов
    # Используем анализ контуров текста
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2
    )
    
    # Находим контуры
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    # Анализируем размеры контуров (размеры символов)
    font_sizes = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if 10 < w < 200 and 10 < h < 200:  # Фильтруем по размеру
            font_sizes.append((w, h))
    
    if len(font_sizes) < 2:
        return {
            'detected': False,
            'score': 0.0,
            'description': 'Недостаточно текста для анализа'
        }
    
    # Вычисляем вариацию размеров шрифтов
    widths = [s[0] for s in font_sizes]
    heights = [s[1] for s in font_sizes]
    
    width_cv = np.std(widths) / np.mean(widths) if np.mean(widths) > 0 else 0
    height_cv = np.std(heights) / np.mean(heights) if np.mean(heights) > 0 else 0
    
    # Высокая вариация может указывать на подделку
    anomaly_score = min((width_cv + height_cv) / 2.0, 1.0)
    
    detected = anomaly_score > 0.3  # Порог
    
    return {
        'detected': bool(detected),
        'score': float(anomaly_score),
        'description': f'Вариация размеров шрифтов: {anomaly_score:.2f}',
        'font_size_variation': float((width_cv + height_cv) / 2.0)
    }


def detect_color_anomalies(
    image: np.ndarray,
    features: Dict[str, float]
) -> Dict[str, any]:
    """
    Детектирует аномалии в цветах/градиентах
    
    Returns:
        Словарь с информацией об аномалиях цветов
    """
    # Проверяем наличие необычных цветовых переходов
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    
    # Вычисляем градиенты
    grad_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    grad_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    magnitude = np.sqrt(grad_x**2 + grad_y**2)
    
    # Резкие цветовые переходы могут указывать на редактирование
    sharp_transitions = np.sum(magnitude > 100) / (magnitude.shape[0] * magnitude.shape[1])
    
    # Проверяем цветовую консистентность
    # Вычисляем стандартное отклонение цветов в разных областях
    h, w = image.shape[:2]
    regions = [
        image[:h//2, :w//2],  # Верхний левый
        image[:h//2, w//2:],  # Верхний правый
        image[h//2:, :w//2],  # Нижний левый
        image[h//2:, w//2:]   # Нижний правый
    ]
    
    region_colors = []
    for region in regions:
        mean_color = np.mean(region, axis=(0, 1))
        region_colors.append(mean_color)
    
    # Вычисляем вариацию между регионами
    color_variation = np.std(region_colors, axis=0)
    color_variation_score = np.mean(color_variation) / 255.0
    
    # Комбинируем признаки
    anomaly_score = min((sharp_transitions * 0.5 + color_variation_score * 0.5), 1.0)
    
    detected = anomaly_score > 0.4
    
    return {
        'detected': bool(detected),
        'score': float(anomaly_score),
        'description': f'Аномалии в цветах: резкие переходы {sharp_transitions:.2f}, вариация {color_variation_score:.2f}',
        'sharp_transitions': float(sharp_transitions),
        'color_variation': float(color_variation_score)
    }


def detect_layout_anomalies(
    image: np.ndarray,
    features: Dict[str, float]
) -> Dict[str, any]:
    """
    Детектирует аномалии в структуре/макете
    
    Returns:
        Словарь с информацией об аномалиях структуры
    """
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    
    # Проверяем симметрию (нарушенная симметрия может указывать на редактирование)
    symmetry_score = features.get('symmetry_score', 0.5)
    symmetry_anomaly = 1.0 - symmetry_score  # Низкая симметрия = аномалия
    
    # Проверяем плотность краев (необычная структура)
    edge_density = features.get('edge_density', 0.1)
    # Нормальные чеки имеют определенную плотность краев
    # Слишком низкая или высокая может быть аномалией
    normal_edge_range = (0.05, 0.3)
    if edge_density < normal_edge_range[0] or edge_density > normal_edge_range[1]:
        edge_anomaly = abs(edge_density - np.mean(normal_edge_range)) / np.mean(normal_edge_range)
    else:
        edge_anomaly = 0.0
    
    # Проверяем количество текстовых областей
    text_regions = features.get('text_regions_count', 0)
    # Нормальные чеки имеют определенное количество текстовых областей
    normal_text_range = (5, 50)
    if text_regions < normal_text_range[0] or text_regions > normal_text_range[1]:
        text_anomaly = abs(text_regions - np.mean(normal_text_range)) / np.mean(normal_text_range)
        text_anomaly = min(text_anomaly, 1.0)
    else:
        text_anomaly = 0.0
    
    # Комбинируем признаки
    anomaly_score = min((symmetry_anomaly * 0.4 + edge_anomaly * 0.3 + text_anomaly * 0.3), 1.0)
    
    detected = anomaly_score > 0.3
    
    return {
        'detected': bool(detected),
        'score': float(anomaly_score),
        'description': f'Аномалии структуры: симметрия {symmetry_score:.2f}, края {edge_density:.2f}, текст {text_regions}',
        'symmetry_anomaly': float(symmetry_anomaly),
        'edge_anomaly': float(edge_anomaly),
        'text_anomaly': float(text_anomaly)
    }


def detect_manipulation_anomalies(
    image: np.ndarray,
    features: Dict[str, float]
) -> Dict[str, any]:
    """
    Детектирует признаки редактирования (клонирование, ретушь)
    
    Returns:
        Словарь с информацией о манипуляциях
    """
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    
    # Детекция клонирования (copy-paste)
    # Ищем повторяющиеся паттерны
    clone_score = detect_cloning(gray)
    
    # Детекция ретуши (inpainting)
    # Ищем области с необычной текстурой
    inpainting_score = detect_inpainting(gray)
    
    # Детекция артефактов сжатия (может указывать на повторное сохранение)
    compression_artifacts = features.get('compression_artifacts', 0.0)
    
    # Детекция размытия (может указывать на размытие после редактирования)
    blur_score = features.get('blur_score', 0.0)
    # Локальное размытие может быть признаком редактирования
    local_blur_anomaly = detect_local_blur(gray)
    
    # Комбинируем признаки
    anomaly_score = min((
        clone_score * 0.3 +
        inpainting_score * 0.3 +
        compression_artifacts * 0.2 +
        local_blur_anomaly * 0.2
    ), 1.0)
    
    detected = anomaly_score > 0.35
    
    return {
        'detected': bool(detected),
        'score': float(anomaly_score),
        'description': f'Признаки редактирования: клонирование {clone_score:.2f}, ретушь {inpainting_score:.2f}',
        'cloning_score': float(clone_score),
        'inpainting_score': float(inpainting_score),
        'compression_artifacts': float(compression_artifacts),
        'local_blur_anomaly': float(local_blur_anomaly)
    }


def detect_cloning(gray: np.ndarray) -> float:
    """
    Детектирует клонирование (copy-paste)
    
    Returns:
        Оценка наличия клонирования (0-1)
    """
    # Упрощенный метод: ищем похожие паттерны
    h, w = gray.shape
    
    # Разбиваем на блоки
    block_size = 32
    blocks = []
    positions = []
    
    for i in range(0, h - block_size, block_size // 2):
        for j in range(0, w - block_size, block_size // 2):
            block = gray[i:i+block_size, j:j+block_size]
            blocks.append(block.flatten())
            positions.append((i, j))
    
    if len(blocks) < 2:
        return 0.0
    
    blocks = np.array(blocks)
    
    # Вычисляем попарные корреляции
    # Ищем очень похожие блоки (возможно клонирование)
    max_correlation = 0.0
    similar_pairs = 0
    
    for i in range(len(blocks)):
        for j in range(i + 1, len(blocks)):
            # Вычисляем расстояние между блоками
            correlation = np.corrcoef(blocks[i], blocks[j])[0, 1]
            
            if not np.isnan(correlation) and correlation > 0.95:  # Очень похожие
                # Проверяем, что блоки не соседние (соседние могут быть похожи естественно)
                pos1 = positions[i]
                pos2 = positions[j]
                distance = np.sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)
                
                if distance > block_size * 2:  # Не соседние
                    similar_pairs += 1
                    max_correlation = max(max_correlation, correlation)
    
    # Нормализуем
    total_pairs = len(blocks) * (len(blocks) - 1) // 2
    clone_score = min(similar_pairs / max(total_pairs / 100, 1), 1.0)
    
    return float(clone_score)


def detect_inpainting(gray: np.ndarray) -> float:
    """
    Детектирует ретушь (inpainting)
    
    Returns:
        Оценка наличия ретуши (0-1)
    """
    # Inpainting обычно создает области с необычной текстурой
    # Используем анализ текстур
    
    # Вычисляем локальные бинарные паттерны (LBP)
    from skimage.feature import local_binary_pattern
    
    try:
        # LBP для анализа текстуры
        radius = 3
        n_points = 8 * radius
        lbp = local_binary_pattern(gray, n_points, radius, method='uniform')
        
        # Вычисляем гистограмму LBP
        hist, _ = np.histogram(lbp.ravel(), bins=256, range=(0, 256))
        hist = hist.astype(float)
        hist /= (hist.sum() + 1e-7)  # Нормализуем
        
        # Области с необычной текстурой (низкая энтропия гистограммы)
        entropy = -np.sum(hist * np.log(hist + 1e-7))
        max_entropy = np.log(256)
        
        # Низкая энтропия может указывать на ретушь
        inpainting_score = 1.0 - (entropy / max_entropy)
        
        return float(inpainting_score)
    except ImportError:
        # Если skimage недоступен, используем упрощенный метод
        # Анализируем вариацию градиентов
        grad_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
        grad_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
        magnitude = np.sqrt(grad_x**2 + grad_y**2)
        
        # Области с очень низкой или очень высокой вариацией могут быть ретушью
        std_magnitude = np.std(magnitude)
        mean_magnitude = np.mean(magnitude)
        
        if mean_magnitude > 0:
            cv_score = std_magnitude / mean_magnitude
            # Низкая вариация может указывать на ретушь
            inpainting_score = max(0.0, 1.0 - cv_score * 2)
        else:
            inpainting_score = 0.0
        
        return float(inpainting_score)


def detect_local_blur(gray: np.ndarray) -> float:
    """
    Детектирует локальное размытие (может указывать на редактирование)
    
    Returns:
        Оценка локального размытия (0-1)
    """
    # Разбиваем на блоки и анализируем резкость каждого
    h, w = gray.shape
    block_size = 64
    
    blur_scores = []
    
    for i in range(0, h - block_size, block_size):
        for j in range(0, w - block_size, block_size):
            block = gray[i:i+block_size, j:j+block_size]
            
            # Laplacian variance для блока
            laplacian_var = cv2.Laplacian(block, cv2.CV_64F).var()
            blur_scores.append(laplacian_var)
    
    if len(blur_scores) < 2:
        return 0.0
    
    # Вычисляем вариацию резкости между блоками
    # Большая вариация может указывать на локальное редактирование
    mean_blur = np.mean(blur_scores)
    std_blur = np.std(blur_scores)
    
    if mean_blur > 0:
        cv_blur = std_blur / mean_blur
        # Высокая вариация = локальное размытие
        local_blur_score = min(cv_blur / 2.0, 1.0)
    else:
        local_blur_score = 0.0
    
    return float(local_blur_score)

