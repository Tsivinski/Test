"""PDF processing service."""
from pathlib import Path
from typing import List, Optional
import logging

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False
    logging.warning("PyMuPDF not available. PDF processing will be limited.")

from PIL import Image
import io

logger = logging.getLogger(__name__)


class PDFProcessor:
    """Сервис для обработки PDF файлов."""
    
    def __init__(self, dpi: int = 300):
        """
        Инициализация процессора.
        
        Args:
            dpi: DPI для извлечения изображений
        """
        self.dpi = dpi
        
        if not PYMUPDF_AVAILABLE:
            raise ImportError("PyMuPDF is required for PDF processing. Install with: pip install PyMuPDF")
    
    def extract_pages_as_images(
        self,
        pdf_path: Path,
        output_dir: Path,
        max_pages: Optional[int] = None
    ) -> List[Path]:
        """
        Извлечение страниц из PDF как изображений.
        
        Args:
            pdf_path: Путь к PDF файлу
            output_dir: Директория для сохранения изображений
            max_pages: Максимальное количество страниц (None = все)
            
        Returns:
            Список путей к извлеченным изображениям
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        
        doc = fitz.open(pdf_path)
        pages = []
        
        num_pages = min(len(doc), max_pages) if max_pages else len(doc)
        
        for page_num in range(num_pages):
            try:
                page = doc[page_num]
                
                # Преобразование страницы в изображение
                mat = fitz.Matrix(self.dpi / 72, self.dpi / 72)
                pix = page.get_pixmap(matrix=mat)
                
                # Сохранение изображения
                img_path = output_dir / f"page_{page_num + 1:03d}.png"
                pix.save(str(img_path))
                
                pages.append(img_path)
                
                logger.info(f"Extracted page {page_num + 1} from {pdf_path.name}")
                
            except Exception as e:
                logger.error(f"Error extracting page {page_num + 1}: {e}")
                continue
        
        doc.close()
        
        return pages
    
    def get_first_page_as_image(
        self,
        pdf_path: Path,
        output_path: Optional[Path] = None
    ) -> Optional[Path]:
        """
        Получение первой страницы PDF как изображения.
        
        Args:
            pdf_path: Путь к PDF файлу
            output_path: Путь для сохранения (опционально)
            
        Returns:
            Путь к изображению или None
        """
        try:
            doc = fitz.open(pdf_path)
            
            if len(doc) == 0:
                logger.warning(f"PDF has no pages: {pdf_path}")
                return None
            
            page = doc[0]
            mat = fitz.Matrix(self.dpi / 72, self.dpi / 72)
            pix = page.get_pixmap(matrix=mat)
            
            if output_path is None:
                output_path = pdf_path.parent / f"{pdf_path.stem}_page_1.png"
            
            pix.save(str(output_path))
            doc.close()
            
            return output_path
            
        except Exception as e:
            logger.error(f"Error extracting first page: {e}")
            return None
    
    def get_pdf_info(self, pdf_path: Path) -> dict:
        """
        Получение информации о PDF файле.
        
        Args:
            pdf_path: Путь к PDF файлу
            
        Returns:
            Словарь с информацией о PDF
        """
        try:
            doc = fitz.open(pdf_path)
            
            info = {
                "page_count": len(doc),
                "metadata": doc.metadata,
                "file_size": pdf_path.stat().st_size,
                "is_encrypted": doc.is_encrypted
            }
            
            doc.close()
            
            return info
            
        except Exception as e:
            logger.error(f"Error getting PDF info: {e}")
            return {
                "page_count": 0,
                "metadata": {},
                "file_size": 0,
                "is_encrypted": False,
                "error": str(e)
            }
    
    def extract_text_from_pdf(self, pdf_path: Path) -> str:
        """
        Извлечение текста из PDF файла.
        
        Args:
            pdf_path: Путь к PDF файлу
            
        Returns:
            Извлеченный текст
        """
        try:
            doc = fitz.open(pdf_path)
            text = ""
            
            for page in doc:
                text += page.get_text()
            
            doc.close()
            
            return text.strip()
            
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
            return ""

