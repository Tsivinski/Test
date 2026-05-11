"""
Извлечение визуальных признаков из изображений чеков
"""

import logging
from typing import Dict, List, Tuple

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


def extract_visual_features(image: np.ndarray) -> Dict[str, float]:
    """
    Извлекает визуальные признаки из изображения чека
    
    Args:
        image: Изображение в формате numpy array (RGB)
    
    Returns:
        Словарь с визуальными признаками
    """
    features = {}
    
    # Цветовая схема
    color_features = extract_color_features(image)
    features.update(color_features)
    
    # Структурные признаки
    structure_features = extract_structure_features(image)
    features.update(structure_features)
    
    # Качество изображения
    quality_features = extract_quality_features(image)
    features.update(quality_features)
    
    return features


def extract_color_features(image: np.ndarray) -> Dict[str, float]:
    """
    Извлекает признаки цветовой схемы
    
    Returns:
        Словарь с цветовыми признаками
    """
    features = {}
    
    # Доминирующие цвета (K-means)
    dominant_colors = get_dominant_colors(image, k=5)
    features['dominant_color_1_r'] = float(dominant_colors[0][0] / 255.0)
    features['dominant_color_1_g'] = float(dominant_colors[0][1] / 255.0)
    features['dominant_color_1_b'] = float(dominant_colors[0][2] / 255.0)
    
    # Средний цвет
    mean_color = np.mean(image, axis=(0, 1))
    features['mean_color_r'] = float(mean_color[0] / 255.0)
    features['mean_color_g'] = float(mean_color[1] / 255.0)
    features['mean_color_b'] = float(mean_color[2] / 255.0)
    
    # Стандартное отклонение цветов (показатель разнообразия)
    std_color = np.std(image, axis=(0, 1))
    features['std_color_r'] = float(std_color[0] / 255.0)
    features['std_color_g'] = float(std_color[1] / 255.0)
    features['std_color_b'] = float(std_color[2] / 255.0)
    
    # Наличие градиентов
    features['has_gradient'] = float(detect_gradients(image))
    
    return features


def extract_structure_features(image: np.ndarray) -> Dict[str, float]:
    """
    Извлекает структурные признаки (расположение элементов)
    
    Returns:
        Словарь со структурными признаками
    """
    features = {}
    
    # Конвертируем в grayscale для анализа структуры
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    
    # Детекция краев
    edges = cv2.Canny(gray, 50, 150)
    edge_density = np.sum(edges > 0) / (edges.shape[0] * edges.shape[1])
    features['edge_density'] = float(edge_density)
    
    # Горизонтальные и вертикальные линии
    horizontal_lines = detect_horizontal_lines(gray)
    vertical_lines = detect_vertical_lines(gray)
    features['horizontal_lines_count'] = float(horizontal_lines)
    features['vertical_lines_count'] = float(vertical_lines)
    
    # Текстовые области (детекция через контуры)
    text_regions = detect_text_regions(gray)
    features['text_regions_count'] = float(text_regions)
    
    # Симметрия (показатель структурированности)
    symmetry_score = calculate_symmetry(gray)
    features['symmetry_score'] = float(symmetry_score)
    
    return features


def extract_quality_features(image: np.ndarray) -> Dict[str, float]:
    """
    Извлекает признаки качества изображения
    
    Returns:
        Словарь с признаками качества
    """
    features = {}
    
    # Конвертируем в grayscale
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    
    # Резкость (Laplacian variance)
    laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    features['sharpness'] = float(min(laplacian_var / 1000.0, 1.0))  # Нормализуем
    
    # Размытие (Blur detection)
    blur_score = detect_blur(gray)
    features['blur_score'] = float(blur_score)
    
    # Контраст
    contrast = np.std(gray)
    features['contrast'] = float(min(contrast / 128.0, 1.0))  # Нормализуем
    
    # Яркость
    brightness = np.mean(gray)
    features['brightness'] = float(brightness / 255.0)
    
    # Наличие артефактов сжатия
    compression_artifacts = detect_compression_artifacts(gray)
    features['compression_artifacts'] = float(compression_artifacts)
    
    return features


def get_dominant_colors(image: np.ndarray, k: int = 5) -> List[Tuple[int, int, int]]:
    """
    Находит доминирующие цвета с помощью K-means
    
    Args:
        image: Изображение
        k: Количество цветов
    
    Returns:
        Список RGB цветов
    """
    # Reshape для K-means
    pixels = image.reshape(-1, 3)
    pixels = np.float32(pixels)
    
    # K-means
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, labels, centers = cv2.kmeans(
        pixels, k, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS
    )
    
    # Конвертируем обратно в int
    centers = np.uint8(centers)
    
    return [tuple(centers[i]) for i in range(k)]


def detect_gradients(image: np.ndarray) -> bool:
    """
    Детектирует наличие градиентов в изображении
    
    Returns:
        True если есть градиенты
    """
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    
    # Вычисляем градиенты
    grad_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    grad_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    
    # Магнитуда градиента
    magnitude = np.sqrt(grad_x**2 + grad_y**2)
    
    # Если средняя магнитуда выше порога, есть градиенты
    return np.mean(magnitude) > 30


def detect_horizontal_lines(gray: np.ndarray) -> int:
    """
    Детектирует горизонтальные линии
    
    Returns:
        Количество горизонтальных линий
    """
    # Hough Lines для горизонтальных линий
    edges = cv2.Canny(gray, 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi/180, 100, minLineLength=50, maxLineGap=10)
    
    if lines is None:
        return 0
    
    # Фильтруем горизонтальные линии (угол близок к 0 или 180)
    horizontal_count = 0
    for line in lines:
        x1, y1, x2, y2 = line[0]
        angle = np.abs(np.arctan2(y2 - y1, x2 - x1) * 180 / np.pi)
        if angle < 10 or angle > 170:  # Горизонтальная линия
            horizontal_count += 1
    
    return horizontal_count


def detect_vertical_lines(gray: np.ndarray) -> int:
    """
    Детектирует вертикальные линии
    
    Returns:
        Количество вертикальных линий
    """
    # Hough Lines для вертикальных линий
    edges = cv2.Canny(gray, 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi/180, 100, minLineLength=50, maxLineGap=10)
    
    if lines is None:
        return 0
    
    # Фильтруем вертикальные линии (угол близок к 90)
    vertical_count = 0
    for line in lines:
        x1, y1, x2, y2 = line[0]
        angle = np.abs(np.arctan2(y2 - y1, x2 - x1) * 180 / np.pi)
        if 80 < angle < 100:  # Вертикальная линия
            vertical_count += 1
    
    return vertical_count


def detect_text_regions(gray: np.ndarray) -> int:
    """
    Детектирует текстовые области
    
    Returns:
        Количество текстовых областей
    """
    # Используем морфологические операции для детекции текста
    # Адаптивный threshold
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2
    )
    
    # Морфологическая операция для соединения символов
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    dilated = cv2.dilate(binary, kernel, iterations=2)
    
    # Находим контуры
    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    # Фильтруем по размеру (текстовые области обычно определенного размера)
    text_regions = 0
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        area = w * h
        aspect_ratio = h / w if w > 0 else 0
        
        # Текстовые области обычно имеют определенные пропорции
        if 50 < area < 5000 and 0.1 < aspect_ratio < 10:
            text_regions += 1
    
    return text_regions


def calculate_symmetry(gray: np.ndarray) -> float:
    """
    Вычисляет оценку симметрии изображения
    
    Returns:
        Оценка симметрии (0-1)
    """
    h, w = gray.shape
    
    # Вертикальная симметрия
    left_half = gray[:, :w//2]
    right_half = cv2.flip(gray[:, w//2:], 1)
    
    # Обрезаем до одинакового размера
    min_width = min(left_half.shape[1], right_half.shape[1])
    left_half = left_half[:, :min_width]
    right_half = right_half[:, :min_width]
    
    # Вычисляем корреляцию
    vertical_symmetry = np.corrcoef(
        left_half.flatten(), right_half.flatten()
    )[0, 1]
    
    # Горизонтальная симметрия
    top_half = gray[:h//2, :]
    bottom_half = cv2.flip(gray[h//2:, :], 0)
    
    min_height = min(top_half.shape[0], bottom_half.shape[0])
    top_half = top_half[:min_height, :]
    bottom_half = bottom_half[:min_height, :]
    
    horizontal_symmetry = np.corrcoef(
        top_half.flatten(), bottom_half.flatten()
    )[0, 1]
    
    # Средняя симметрия
    return float((abs(vertical_symmetry) + abs(horizontal_symmetry)) / 2.0)


def detect_blur(gray: np.ndarray) -> float:
    """
    Детектирует размытие изображения
    
    Returns:
        Оценка размытия (0-1, где 1 - очень размыто)
    """
    # Laplacian variance
    laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    
    # Нормализуем (обычно хорошие изображения имеют var > 100)
    blur_score = 1.0 - min(laplacian_var / 100.0, 1.0)
    
    return float(blur_score)


def detect_compression_artifacts(gray: np.ndarray) -> float:
    """
    Детектирует артефакты сжатия
    
    Returns:
        Оценка наличия артефактов (0-1)
    """
    # DCT для детекции блоковых артефактов JPEG
    # Упрощенная версия: ищем повторяющиеся паттерны
    h, w = gray.shape
    
    # Разбиваем на блоки 8x8 (стандартный размер JPEG)
    block_size = 8
    artifacts_score = 0.0
    block_count = 0
    
    for i in range(0, h - block_size, block_size):
        for j in range(0, w - block_size, block_size):
            block = gray[i:i+block_size, j:j+block_size]
            
            # Вычисляем вариацию внутри блока
            block_var = np.var(block)
            
            # Если вариация очень низкая, возможно артефакт
            if block_var < 10:
                artifacts_score += 1.0
            
            block_count += 1
    
    return float(artifacts_score / block_count if block_count > 0 else 0.0)

