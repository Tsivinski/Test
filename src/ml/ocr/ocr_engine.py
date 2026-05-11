"""OCR engine with multiple backends."""
from pathlib import Path
from typing import Optional, Dict, Any, List
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class OCREngine(str, Enum):
    """Доступные OCR движки."""
    TESSERACT = "tesseract"
    EASYOCR = "easyocr"
    PADDLEOCR = "paddleocr"


class OCRResult:
    """Результат OCR."""
    
    def __init__(self, text: str, confidence: float, engine: str, metadata: Optional[Dict] = None):
        self.text = text
        self.confidence = confidence
        self.engine = engine
        self.metadata = metadata or {}
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text,
            "confidence": self.confidence,
            "engine": self.engine,
            "metadata": self.metadata
        }


class OCRService:
    """Сервис для распознавания текста с изображений."""
    
    def __init__(self, default_engine: OCREngine = OCREngine.TESSERACT):
        """
        Инициализация OCR сервиса.
        
        Args:
            default_engine: Движок по умолчанию
        """
        self.default_engine = default_engine
        self._tesseract = None
        self._easyocr = None
        self._paddleocr = None
    
    def _init_tesseract(self):
        """Инициализация Tesseract."""
        if self._tesseract is None:
            try:
                import pytesseract
                self._tesseract = pytesseract
                logger.info("Tesseract initialized")
            except ImportError:
                logger.warning("pytesseract not available")
                self._tesseract = False
    
    def _init_easyocr(self):
        """Инициализация EasyOCR."""
        if self._easyocr is None:
            try:
                import easyocr
                self._easyocr = easyocr.Reader(['ru', 'en'], gpu=False)
                logger.info("EasyOCR initialized")
            except ImportError:
                logger.warning("easyocr not available")
                self._easyocr = False
            except Exception as e:
                logger.error(f"Error initializing EasyOCR: {e}")
                self._easyocr = False
    
    def _init_paddleocr(self):
        """Инициализация PaddleOCR."""
        if self._paddleocr is None:
            try:
                from paddleocr import PaddleOCR
                self._paddleocr = PaddleOCR(
                    use_angle_cls=True,
                    lang='ru',
                    use_gpu=False
                )
                logger.info("PaddleOCR initialized")
            except ImportError:
                logger.warning("paddleocr not available")
                self._paddleocr = False
            except Exception as e:
                logger.error(f"Error initializing PaddleOCR: {e}")
                self._paddleocr = False
    
    def ocr_with_tesseract(self, image_path: Path) -> Optional[OCRResult]:
        """
        OCR с использованием Tesseract.
        
        Args:
            image_path: Путь к изображению
            
        Returns:
            OCRResult или None
        """
        self._init_tesseract()
        
        if not self._tesseract:
            return None
        
        try:
            from PIL import Image
            
            img = Image.open(image_path)
            text = self._tesseract.image_to_string(img, lang='rus+eng')
            
            # Получение confidence
            data = self._tesseract.image_to_data(img, lang='rus+eng', output_type=self._tesseract.Output.DICT)
            confidences = [int(conf) for conf in data['conf'] if int(conf) > 0]
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0
            
            return OCRResult(
                text=text.strip(),
                confidence=avg_confidence / 100.0,
                engine="tesseract"
            )
            
        except Exception as e:
            logger.error(f"Tesseract OCR error: {e}")
            return None
    
    def ocr_with_easyocr(self, image_path: Path) -> Optional[OCRResult]:
        """
        OCR с использованием EasyOCR.
        
        Args:
            image_path: Путь к изображению
            
        Returns:
            OCRResult или None
        """
        self._init_easyocr()
        
        if not self._easyocr:
            return None
        
        try:
            result = self._easyocr.readtext(str(image_path))
            
            # Объединение всех распознанных текстов
            texts = [item[1] for item in result]
            confidences = [item[2] for item in result]
            
            text = '\n'.join(texts)
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0
            
            return OCRResult(
                text=text.strip(),
                confidence=avg_confidence,
                engine="easyocr",
                metadata={"num_detections": len(result)}
            )
            
        except Exception as e:
            logger.error(f"EasyOCR error: {e}")
            return None
    
    def ocr_with_paddleocr(self, image_path: Path) -> Optional[OCRResult]:
        """
        OCR с использованием PaddleOCR.
        
        Args:
            image_path: Путь к изображению
            
        Returns:
            OCRResult или None
        """
        self._init_paddleocr()
        
        if not self._paddleocr:
            return None
        
        try:
            result = self._paddleocr.ocr(str(image_path), cls=True)
            
            if not result or not result[0]:
                return OCRResult(text="", confidence=0.0, engine="paddleocr")
            
            # Извлечение текстов и confidence
            texts = []
            confidences = []
            
            for line in result[0]:
                if line:
                    texts.append(line[1][0])
                    confidences.append(line[1][1])
            
            text = '\n'.join(texts)
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0
            
            return OCRResult(
                text=text.strip(),
                confidence=avg_confidence,
                engine="paddleocr",
                metadata={"num_lines": len(texts)}
            )
            
        except Exception as e:
            logger.error(f"PaddleOCR error: {e}")
            return None
    
    def ocr(
        self,
        image_path: Path,
        engine: Optional[OCREngine] = None,
        try_all: bool = False
    ) -> Optional[OCRResult]:
        """
        Распознавание текста с изображения.
        
        Args:
            image_path: Путь к изображению
            engine: Конкретный движок (опционально)
            try_all: Попробовать все движки и выбрать лучший
            
        Returns:
            OCRResult или None
        """
        if try_all:
            return self.ocr_best(image_path)
        
        engine = engine or self.default_engine
        
        if engine == OCREngine.TESSERACT:
            return self.ocr_with_tesseract(image_path)
        elif engine == OCREngine.EASYOCR:
            return self.ocr_with_easyocr(image_path)
        elif engine == OCREngine.PADDLEOCR:
            return self.ocr_with_paddleocr(image_path)
        else:
            logger.error(f"Unknown OCR engine: {engine}")
            return None
    
    def ocr_best(self, image_path: Path) -> Optional[OCRResult]:
        """
        Попробовать все доступные движки и выбрать лучший результат.
        
        Args:
            image_path: Путь к изображению
            
        Returns:
            Лучший OCRResult или None
        """
        results = []
        
        # Попытка с каждым движком
        for engine_func in [self.ocr_with_tesseract, 
                           self.ocr_with_easyocr, 
                           self.ocr_with_paddleocr]:
            result = engine_func(image_path)
            if result and result.text:
                results.append(result)
        
        if not results:
            return None
        
        # Выбор лучшего по confidence
        best_result = max(results, key=lambda x: x.confidence)
        
        logger.info(
            f"Best OCR result from {best_result.engine} "
            f"with confidence {best_result.confidence:.2f}"
        )
        
        return best_result

