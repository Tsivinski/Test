# STAGE_4_FILES.md - Этап 4: Обработка файлов

**Дата создания:** 2025-12-14  
**Статус:** Детальный план реализации  
**Приоритет:** Критично

---

## Цель этапа

Реализовать полную систему обработки файлов: структуру хранения, загрузку файлов, извлечение страниц из PDF, предобработку изображений, создание thumbnails, chunked upload, дедупликацию и карантин.

---

## Обзор задач

- **Задача 4.1:** Создание структуры хранения файлов
- **Задача 4.2:** Реализация загрузки файлов (API)
- **Задача 4.3:** Реализация извлечения страниц из PDF
- **Задача 4.4:** Реализация предобработки изображений
- **Задача 4.5:** Реализация создания thumbnails
- **Задача 4.6:** Реализация chunked upload для больших файлов
- **Задача 4.7:** Реализация дедупликации файлов
- **Задача 4.8:** Реализация механизма карантина

**Общее время:** ~20-25 часов

---

## Задача 4.1: Создание структуры хранения файлов

### Цель
Создать структуру директорий для хранения файлов согласно `FILE_STORAGE_ARCHITECTURE.md`.

### Детальные шаги

#### 1. Создание структуры папок

```bash
mkdir -p storage/{documents,exports,models,temp,cache,quarantine}
```

#### 2. Создание утилиты для управления путями

Создать файл `backend/src/utils/paths.py`:

```python
from pathlib import Path
import os

STORAGE_ROOT = Path(os.getenv("STORAGE_ROOT", "storage"))

def get_document_path(company_id: int, user_id: int, document_id: int) -> Path:
    """Получить путь к директории документа"""
    return STORAGE_ROOT / "documents" / str(company_id) / str(user_id) / str(document_id)

def get_document_file_path(company_id: int, user_id: int, document_id: int, filename: str) -> Path:
    """Получить путь к файлу документа"""
    return get_document_path(company_id, user_id, document_id) / filename
```

### Критерии готовности

- [ ] Структура папок создана
- [ ] Утилита для путей создана

---

## Задача 4.2: Реализация загрузки файлов (API)

### Цель
Создать API endpoint для загрузки файлов с валидацией и сохранением.

### Детальные шаги

#### 1. Создание endpoint

Создать endpoint `POST /api/v1/documents/upload`:
- Валидация файла (размер, тип)
- Сохранение файла на диск
- Создание записи в БД
- Дедупликация (если используется file_storage)

### Критерии готовности

- [ ] Endpoint создан
- [ ] Валидация работает
- [ ] Файлы сохраняются
- [ ] Тесты проходят

---

## Задача 4.3: Реализация извлечения страниц из PDF

### Цель
Реализовать извлечение страниц из PDF как изображений (300 DPI).

### Детальные шаги

#### 1. Установка библиотек

```bash
pip install PyMuPDF pillow
```

#### 2. Создание утилиты

Создать файл `backend/src/utils/pdf_extractor.py`:

```python
import fitz  # PyMuPDF
from PIL import Image
from pathlib import Path

def extract_pages_from_pdf(pdf_path: Path, output_dir: Path, dpi: int = 300):
    """Извлечение страниц из PDF как изображений"""
    doc = fitz.open(pdf_path)
    pages = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        pix = page.get_pixmap(matrix=fitz.Matrix(dpi/72, dpi/72))
        img_path = output_dir / f"page_{page_num+1:03d}.png"
        pix.save(str(img_path))
        pages.append(img_path)
    
    doc.close()
    return pages
```

### Критерии готовности

- [ ] Утилита создана
- [ ] Страницы извлекаются (300 DPI)
- [ ] Тесты проходят

---

## Задача 4.4: Реализация предобработки изображений

### Цель
Реализовать предобработку изображений: контраст, шумоподавление, выравнивание, нормализация.

### Детальные шаги

#### 1. Установка библиотек

```bash
pip install opencv-python scikit-image
```

#### 2. Создание утилиты

Создать файл `backend/src/utils/image_preprocessing.py`:

```python
import cv2
import numpy as np
from skimage import restoration

def preprocess_image(image_path: Path) -> np.ndarray:
    """Предобработка изображения"""
    img = cv2.imread(str(image_path))
    
    # Контрастное улучшение (CLAHE)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
    img = clahe.apply(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    
    # Шумоподавление
    img = cv2.fastNlMeansDenoising(img)
    
    # Выравнивание (deskewing)
    img = deskew_image(img)
    
    # Нормализация яркости
    img = cv2.normalize(img, None, 0, 255, cv2.NORM_MINMAX)
    
    return img
```

### Критерии готовности

- [ ] Утилита создана
- [ ] Все методы предобработки работают
- [ ] Тесты проходят

---

## Задача 4.5: Реализация создания thumbnails

### Цель
Реализовать создание thumbnails разных размеров для отображения в UI.

### Детальные шаги

#### 1. Создание утилиты

Создать файл `backend/src/utils/thumbnails.py`:

```python
from PIL import Image
from pathlib import Path

def create_thumbnail(image_path: Path, output_path: Path, size: tuple = (200, 200)):
    """Создание thumbnail"""
    img = Image.open(image_path)
    img.thumbnail(size, Image.Resampling.LANCZOS)
    img.save(output_path, "JPEG", quality=85, optimize=True)
```

### Критерии готовности

- [ ] Утилита создана
- [ ] Thumbnails создаются
- [ ] Тесты проходят

---

## Задача 4.6: Реализация chunked upload для больших файлов

### Цель
Реализовать загрузку больших файлов по частям (chunks).

### Детальные шаги

#### 1. Создание endpoints

Создать endpoints:
- `POST /api/v1/documents/upload/chunk` - загрузка chunk
- `POST /api/v1/documents/upload/complete` - завершение загрузки

#### 2. Реализация логики

Сохранение chunks во временную папку, объединение, валидация целостности.

### Критерии готовности

- [ ] Endpoints созданы
- [ ] Chunked upload работает
- [ ] Тесты проходят

---

## Задача 4.7: Реализация дедупликации файлов

### Цель
Реализовать дедупликацию файлов через таблицу file_storage и симлинки.

### Детальные шаги

#### 1. Реализация логики дедупликации

При загрузке файла:
- Вычислить SHA-256 хеш
- Проверить наличие в file_storage
- Если существует - создать симлинк, увеличить reference_count
- Если нет - сохранить файл, создать запись в file_storage

### Критерии готовности

- [ ] Дедупликация работает
- [ ] Симлинки создаются
- [ ] reference_count управляется
- [ ] Тесты проходят

---

## Задача 4.8: Реализация механизма карантина

### Цель
Реализовать механизм карантина для подозрительных файлов.

### Детальные шаги

#### 1. Создание логики карантина

При обнаружении подозрительного файла:
- Переместить в `storage/quarantine/`
- Записать причину в БД
- Уведомить администратора

### Критерии готовности

- [ ] Механизм карантина работает
- [ ] Файлы перемещаются
- [ ] Уведомления отправляются

---

## Итоговая проверка этапа 4

### Чеклист готовности

- [ ] Задача 4.1: Структура хранения создана
- [ ] Задача 4.2: Загрузка файлов работает
- [ ] Задача 4.3: Извлечение страниц работает
- [ ] Задача 4.4: Предобработка работает
- [ ] Задача 4.5: Thumbnails создаются
- [ ] Задача 4.6: Chunked upload работает
- [ ] Задача 4.7: Дедупликация работает
- [ ] Задача 4.8: Карантин работает

---

**Этап 4 завершен! ✅**

Система обработки файлов полностью реализована.

**Следующий этап:** Этап 5 - ML компоненты
