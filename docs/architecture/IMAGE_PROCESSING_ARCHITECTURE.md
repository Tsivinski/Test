# IMAGE_PROCESSING_ARCHITECTURE.md - Архитектура обработки изображений

**Дата:** 2025-12-14  
**Статус:** Детальное проектирование

---

## 🎯 Цель документа

Определить полную архитектуру обработки изображений для системы PDF Check Auth: форматы изображений, размеры, DPI, предобработка, хранение, оптимизация для разных целей.

---

## 📊 Типы изображений в системе

### 1. Оригинальные страницы документа
**Назначение:** Извлеченные страницы из PDF  
**Использование:** Визуальный анализ, OCR, извлечение данных

### 2. Обработанные изображения
**Назначение:** Предобработанные изображения для анализа  
**Использование:** ML модели, OCR

### 3. Визуализации (heatmaps, attention maps)
**Назначение:** Визуализация результатов анализа  
**Использование:** Explainability панель, отчеты

### 4. Миниатюры (thumbnails)
**Назначение:** Быстрый просмотр документов  
**Использование:** Списки документов, превью

---

## 🖼️ Форматы изображений

### Основной формат: PNG

**Причины выбора PNG:**
- ✅ Без потерь качества (lossless)
- ✅ Поддержка прозрачности
- ✅ Хорошее сжатие для документов
- ✅ Широко поддерживается

**Альтернативные форматы:**
- **JPEG** - для миниатюр (меньший размер)
- **WebP** - опционально для веб (лучшее сжатие)

---

## 📐 Размеры и разрешение (DPI)

### 1. Оригинальные страницы документа

**DPI:** 300 DPI (высокое качество)

**Причины:**
- Достаточно для качественного OCR
- Хорошее качество для визуального анализа
- Баланс между качеством и размером файла

**Размер изображения (A4, 300 DPI):**
- Ширина: 2480 пикселей (8.27 дюйма × 300)
- Высота: 3508 пикселей (11.69 дюйма × 300)
- Разрешение: 2480 × 3508 px

**Формат файла:** PNG  
**Цвет:** RGB (24-bit)  
**Размер файла:** ~5-10 MB (зависит от содержимого)

---

### 2. Обработанные изображения для ML

**DPI:** 300 DPI (сохраняем оригинальное разрешение)

**Предобработка:**
- Улучшение контраста
- Шумоподавление
- Выравнивание (deskew)
- Нормализация яркости

**Размер:** 2480 × 3508 px (оригинальный размер)  
**Формат:** PNG  
**Цвет:** RGB (24-bit)

**Для ML моделей (если требуется ресайз):**
- **EfficientNet-B4:** 224 × 224 px (после ресайза)
- **Vision Transformer:** 384 × 384 px (после ресайза)

**Ресайз выполняется в памяти при загрузке модели, оригинал сохраняется.**

---

### 3. Визуализации (heatmaps, attention maps)

**DPI:** 300 DPI (совпадает с оригиналом)

**Размер:** 2480 × 3508 px (совпадает с оригиналом)  
**Формат:** PNG  
**Цвет:** RGBA (32-bit, с прозрачностью для overlay)

**Типы визуализаций:**
- **Heatmap аномалий** - цветовая карта аномалий
- **Attention map** - карта внимания модели
- **GradCAM** - визуализация градиентов
- **SHAP** - визуализация важности признаков

---

### 4. Миниатюры (thumbnails)

**Размеры:**
- **Маленькая:** 150 × 212 px (для списков)
- **Средняя:** 300 × 424 px (для превью)
- **Большая:** 600 × 848 px (для детального просмотра)

**DPI:** Не применимо (фиксированный размер в пикселях)  
**Формат:** JPEG (для меньшего размера файла)  
**Качество JPEG:** 85% (баланс между качеством и размером)  
**Цвет:** RGB (24-bit)

**Размер файла:**
- Маленькая: ~10-20 KB
- Средняя: ~30-50 KB
- Большая: ~100-200 KB

---

## 🔄 Процесс обработки изображений

### 1. Извлечение страниц из PDF

**Алгоритм:**

```python
# Псевдокод
import fitz  # PyMuPDF
from PIL import Image

def extract_pages_from_pdf(pdf_path: str, output_dir: str, dpi: int = 300):
    """
    Извлекает страницы из PDF в изображения
    
    Args:
        pdf_path: Путь к PDF файлу
        output_dir: Директория для сохранения изображений
        dpi: Разрешение (300 по умолчанию)
    
    Returns:
        List[str]: Список путей к извлеченным изображениям
    """
    doc = fitz.open(pdf_path)
    image_paths = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        
        # Конвертируем страницу в изображение с заданным DPI
        mat = fitz.Matrix(dpi / 72, dpi / 72)  # Масштаб для DPI
        pix = page.get_pixmap(matrix=mat)
        
        # Сохраняем как PNG
        image_path = f"{output_dir}/page_{page_num + 1:03d}.png"
        pix.save(image_path)
        
        image_paths.append(image_path)
    
    doc.close()
    return image_paths
```

---

### 2. Предобработка изображений

**Алгоритм:**

```python
# Псевдокод
import cv2
import numpy as np
from PIL import Image

def preprocess_image(image_path: str, output_path: str):
    """
    Предобрабатывает изображение для анализа
    
    Операции:
    1. Улучшение контраста
    2. Шумоподавление
    3. Выравнивание (deskew)
    4. Нормализация яркости
    """
    # Загружаем изображение
    image = cv2.imread(image_path)
    
    # 1. Конвертируем в grayscale для некоторых операций
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # 2. Улучшение контраста (CLAHE)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    
    # 3. Шумоподавление
    denoised = cv2.fastNlMeansDenoising(enhanced, h=10)
    
    # 4. Выравнивание (deskew)
    deskewed = deskew_image(denoised)
    
    # 5. Нормализация яркости
    normalized = normalize_brightness(deskewed)
    
    # 6. Конвертируем обратно в RGB
    result = cv2.cvtColor(normalized, cv2.COLOR_GRAY2RGB)
    
    # Сохраняем обработанное изображение
    cv2.imwrite(output_path, result)
    
    return output_path


def deskew_image(image):
    """
    Выравнивает наклоненное изображение
    """
    # Определяем угол наклона
    coords = np.column_stack(np.where(image > 0))
    angle = cv2.minAreaRect(coords)[-1]
    
    if angle < -45:
        angle = -(90 + angle)
    else:
        angle = -angle
    
    # Поворачиваем изображение
    (h, w) = image.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    
    return rotated


def normalize_brightness(image):
    """
    Нормализует яркость изображения
    """
    # Вычисляем среднюю яркость
    mean_brightness = np.mean(image)
    target_brightness = 128
    
    # Корректируем яркость
    correction = target_brightness / mean_brightness
    normalized = np.clip(image * correction, 0, 255).astype(np.uint8)
    
    return normalized
```

---

### 3. Создание миниатюр

**Алгоритм:**

```python
# Псевдокод
from PIL import Image

def create_thumbnails(image_path: str, output_dir: str):
    """
    Создает миниатюры разных размеров
    """
    image = Image.open(image_path)
    
    sizes = {
        "small": (150, 212),
        "medium": (300, 424),
        "large": (600, 848)
    }
    
    thumbnails = {}
    
    for size_name, size in sizes.items():
        # Создаем миниатюру с сохранением пропорций
        thumbnail = image.copy()
        thumbnail.thumbnail(size, Image.Resampling.LANCZOS)
        
        # Конвертируем в RGB (если нужно)
        if thumbnail.mode != 'RGB':
            thumbnail = thumbnail.convert('RGB')
        
        # Сохраняем как JPEG
        output_path = f"{output_dir}/thumbnail_{size_name}.jpg"
        thumbnail.save(output_path, "JPEG", quality=85, optimize=True)
        
        thumbnails[size_name] = output_path
    
    return thumbnails
```

---

## 📁 Хранение изображений

### Структура директорий:

```
storage/documents/{company_id}/{user_id}/{document_id}/
├── pages/
│   ├── page_001.png                    # Оригинальная страница (300 DPI, PNG)
│   ├── page_001_processed.png          # Обработанная страница (300 DPI, PNG)
│   ├── page_001_thumbnail_small.jpg   # Миниатюра маленькая (150×212, JPEG)
│   ├── page_001_thumbnail_medium.jpg  # Миниатюра средняя (300×424, JPEG)
│   ├── page_001_thumbnail_large.jpg   # Миниатюра большая (600×848, JPEG)
│   └── ...
├── visualizations/
│   ├── page_001_heatmap.png            # Heatmap (300 DPI, PNG, RGBA)
│   ├── page_001_attention.png         # Attention map (300 DPI, PNG, RGBA)
│   ├── page_001_gradcam.png           # GradCAM (300 DPI, PNG, RGBA)
│   └── page_001_shap.png              # SHAP (300 DPI, PNG, RGBA)
```

---

## 🎨 Спецификации для разных целей

### Таблица спецификаций:

| Цель | Формат | Размер (px) | DPI | Цвет | Размер файла |
|------|--------|-------------|-----|------|--------------|
| Оригинальная страница | PNG | 2480×3508 | 300 | RGB 24-bit | ~5-10 MB |
| Обработанная страница | PNG | 2480×3508 | 300 | RGB 24-bit | ~5-10 MB |
| ML модель (EfficientNet) | PNG | 224×224 | - | RGB 24-bit | ~150 KB |
| ML модель (ViT) | PNG | 384×384 | - | RGB 24-bit | ~450 KB |
| Heatmap | PNG | 2480×3508 | 300 | RGBA 32-bit | ~8-15 MB |
| Миниатюра маленькая | JPEG | 150×212 | - | RGB 24-bit | ~10-20 KB |
| Миниатюра средняя | JPEG | 300×424 | - | RGB 24-bit | ~30-50 KB |
| Миниатюра большая | JPEG | 600×848 | - | RGB 24-bit | ~100-200 KB |

---

## 🔧 Оптимизация изображений

### 1. Сжатие PNG

**Алгоритм:** Использование pngquant или optipng

```python
# Псевдокод
import subprocess

def optimize_png(image_path: str):
    """
    Оптимизирует PNG изображение
    """
    # Используем pngquant для сжатия
    subprocess.run([
        "pngquant",
        "--quality=85-95",  # Сохраняем высокое качество
        "--ext", ".png",
        "--force",
        image_path
    ])
```

---

### 2. Кэширование миниатюр

**Стратегия:** Создавать миниатюры при первом запросе и кэшировать

**Кэш:** Redis или файловая система

**Ключ кэша:** `thumbnail:{document_id}:{page_number}:{size}`

**TTL:** 30 дней

---

## 📊 Метаданные изображений

### Хранение метаданных в БД:

**Таблица `documents`:**
- `image_path` - путь к основному изображению
- `image_width` - ширина изображения (пиксели)
- `image_height` - высота изображения (пиксели)
- `image_dpi` - DPI изображения
- `image_format` - формат (PNG, JPEG)

**Пример:**
```sql
UPDATE documents
SET 
    image_path = 'storage/documents/1/1/doc_12345/pages/page_001.png',
    image_width = 2480,
    image_height = 3508,
    image_dpi = 300,
    image_format = 'PNG'
WHERE document_id = 'doc_12345';
```

---

## 🔄 Конвертация форматов

### Из PDF в изображение:

**Библиотека:** PyMuPDF (fitz)

**Процесс:**
1. Открываем PDF файл
2. Для каждой страницы:
   - Создаем матрицу масштабирования для нужного DPI
   - Конвертируем страницу в pixmap
   - Сохраняем как PNG

**Код:** См. раздел "Извлечение страниц из PDF"

---

### Ресайз для ML моделей:

**Алгоритм:**

```python
# Псевдокод
from PIL import Image

def resize_for_ml(image_path: str, target_size: tuple[int, int]) -> np.ndarray:
    """
    Изменяет размер изображения для ML модели
    
    Args:
        image_path: Путь к изображению
        target_size: Целевой размер (width, height)
    
    Returns:
        np.ndarray: Изображение в формате для модели
    """
    image = Image.open(image_path)
    
    # Ресайз с сохранением пропорций и обрезкой
    image.thumbnail(target_size, Image.Resampling.LANCZOS)
    
    # Создаем новое изображение нужного размера
    resized = Image.new('RGB', target_size, (255, 255, 255))
    
    # Вставляем изображение по центру
    offset = ((target_size[0] - image.size[0]) // 2, (target_size[1] - image.size[1]) // 2)
    resized.paste(image, offset)
    
    # Конвертируем в numpy array
    array = np.array(resized)
    
    # Нормализуем для модели (0-1)
    normalized = array.astype(np.float32) / 255.0
    
    return normalized
```

---

## 🎯 Использование изображений

### 1. Для визуального анализа (Vision AI)

**Требования:**
- Разрешение: 300 DPI
- Формат: PNG (без потерь)
- Предобработка: Улучшение контраста, шумоподавление

**Процесс:**
1. Загружаем оригинальное изображение (2480×3508)
2. Применяем предобработку
3. Ресайзим до размера модели (224×224 или 384×384)
4. Нормализуем (0-1)
5. Подаем в модель

---

### 2. Для OCR

**Требования:**
- Разрешение: 300 DPI (минимум)
- Формат: PNG или JPEG
- Предобработка: Улучшение контраста, выравнивание

**Процесс:**
1. Загружаем оригинальное или обработанное изображение
2. При необходимости применяем дополнительную предобработку
3. Подаем в OCR движок

---

### 3. Для отображения в веб-интерфейсе

**Требования:**
- Миниатюры для списков (150×212)
- Средние изображения для превью (300×424)
- Полные изображения для детального просмотра (оригинальный размер)

**Процесс:**
1. Проверяем наличие миниатюры в кэше
2. Если нет - создаем и кэшируем
3. Отдаем миниатюру клиенту

---

## 🔍 Качество изображений

### Метрики качества:

1. **PSNR (Peak Signal-to-Noise Ratio)** - для оценки качества после обработки
2. **SSIM (Structural Similarity Index)** - для оценки структурного сходства
3. **OCR Accuracy** - точность OCR на изображении

### Минимальные требования:

- **PSNR:** > 30 dB (после обработки)
- **SSIM:** > 0.9 (по сравнению с оригиналом)
- **OCR Accuracy:** > 95% (для качественных документов)

---

## 💾 Оптимизация хранения

### Стратегия:

1. **Оригинальные изображения** - храним всегда (для переобработки)
2. **Обработанные изображения** - храним для быстрого доступа
3. **Миниатюры** - создаем по требованию, кэшируем
4. **Визуализации** - создаем по требованию, кэшируем

### Сжатие:

- **PNG:** Используем оптимизацию (pngquant)
- **JPEG:** Качество 85% для миниатюр
- **WebP:** Опционально для веб (лучшее сжатие)

---

## 🔄 Конвертация DPI

### Изменение DPI:

**Важно:** DPI - это метаданные, не влияет на размер в пикселях

**Для изменения реального разрешения:**
- Увеличить DPI → увеличить размер в пикселях (ресайз)
- Уменьшить DPI → уменьшить размер в пикселях (ресайз)

**Алгоритм:**

```python
# Псевдокод
def change_dpi(image_path: str, target_dpi: int, output_path: str):
    """
    Изменяет DPI изображения (и размер в пикселях)
    """
    image = Image.open(image_path)
    
    # Получаем текущий размер и DPI
    current_dpi = image.info.get('dpi', (72, 72))[0]
    current_size = image.size
    
    # Вычисляем новый размер
    scale_factor = target_dpi / current_dpi
    new_size = (int(current_size[0] * scale_factor), int(current_size[1] * scale_factor))
    
    # Ресайзим изображение
    resized = image.resize(new_size, Image.Resampling.LANCZOS)
    
    # Сохраняем с новым DPI
    resized.save(output_path, dpi=(target_dpi, target_dpi))
```

---

## ✅ Резюме

### Спецификации изображений:

1. ✅ **Оригинальные страницы** - PNG, 300 DPI, 2480×3508 px
2. ✅ **Обработанные страницы** - PNG, 300 DPI, 2480×3508 px
3. ✅ **ML модели** - PNG, ресайз до 224×224 или 384×384 px
4. ✅ **Визуализации** - PNG, RGBA, 300 DPI, 2480×3508 px
5. ✅ **Миниатюры** - JPEG, 150×212 / 300×424 / 600×848 px

### Процессы:

1. ✅ **Извлечение из PDF** - PyMuPDF, 300 DPI
2. ✅ **Предобработка** - OpenCV, улучшение контраста, шумоподавление, выравнивание
3. ✅ **Создание миниатюр** - Pillow, JPEG, качество 85%
4. ✅ **Оптимизация** - pngquant для PNG
5. ✅ **Кэширование** - Redis для миниатюр

---

**Архитектура обработки изображений готова к реализации!**
