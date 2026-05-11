"""Export service for data export."""
import csv
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False
    logging.warning("openpyxl not available. Excel export will be limited.")

from src.models import Document

logger = logging.getLogger(__name__)


def _export_file_name(doc: Document) -> str:
    return doc.original_filename or doc.filename or ""

def _export_bank_name(doc: Document) -> str:
    return doc.extracted_bank or ""

def _export_check_date(doc: Document):
    return doc.extracted_date

def _export_check_number(doc: Document) -> str:
    return doc.extracted_transaction_id or ""


class ExportService:
    """Сервис для экспорта данных в различные форматы."""
    
    def __init__(self, output_dir: Optional[Path] = None):
        """
        Инициализация сервиса.
        
        Args:
            output_dir: Директория для сохранения экспортированных файлов
        """
        self.output_dir = output_dir or Path("exports")
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def export_to_csv(
        self,
        documents: List[Document],
        filename: Optional[str] = None
    ) -> Path:
        """
        Экспорт документов в CSV.
        
        Args:
            documents: Список документов
            filename: Имя файла (опционально)
            
        Returns:
            Путь к созданному файлу
        """
        if not filename:
            filename = f"documents_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        filepath = self.output_dir / filename
        
        # Заголовки
        headers = [
            'Document ID', 'File Name', 'Status', 'Authenticity Status',
            'Authenticity Score', 'Bank Name', 'Amount', 'Check Date',
            'Check Number', 'Created At'
        ]
        
        with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(headers)
            
            for doc in documents:
                chk = _export_check_date(doc)
                row = [
                    doc.document_id,
                    _export_file_name(doc),
                    doc.status,
                    doc.authenticity_status or '',
                    f"{doc.authenticity_score:.2f}" if doc.authenticity_score else '',
                    _export_bank_name(doc),
                    str(doc.extracted_amount) if doc.extracted_amount else '',
                    chk.strftime('%Y-%m-%d') if chk else '',
                    _export_check_number(doc),
                    doc.created_at.strftime('%Y-%m-%d %H:%M:%S')
                ]
                writer.writerow(row)
        
        logger.info(f"Exported {len(documents)} documents to CSV: {filepath}")
        
        return filepath
    
    def export_to_excel(
        self,
        documents: List[Document],
        filename: Optional[str] = None
    ) -> Path:
        """
        Экспорт документов в Excel.
        
        Args:
            documents: Список документов
            filename: Имя файла (опционально)
            
        Returns:
            Путь к созданному файлу
        """
        if not OPENPYXL_AVAILABLE:
            raise ImportError("openpyxl is required for Excel export. Install with: pip install openpyxl")
        
        if not filename:
            filename = f"documents_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        
        filepath = self.output_dir / filename
        
        # Создание workbook
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Documents"
        
        # Заголовки
        headers = [
            'Document ID', 'File Name', 'Status', 'Authenticity Status',
            'Authenticity Score', 'Bank Name', 'Amount', 'Check Date',
            'Check Number', 'Created At'
        ]
        
        # Стиль для заголовков
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        
        for col_num, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_num)
            cell.value = header
            cell.fill = header_fill
            cell.font = header_font
        
        # Данные
        for row_num, doc in enumerate(documents, 2):
            ws.cell(row=row_num, column=1, value=doc.document_id)
            ws.cell(row=row_num, column=2, value=_export_file_name(doc))
            ws.cell(row=row_num, column=3, value=doc.status)
            ws.cell(row=row_num, column=4, value=doc.authenticity_status or '')
            ws.cell(row=row_num, column=5, value=doc.authenticity_score)
            ws.cell(row=row_num, column=6, value=_export_bank_name(doc))
            ws.cell(row=row_num, column=7, value=float(doc.extracted_amount) if doc.extracted_amount else None)
            ws.cell(row=row_num, column=8, value=_export_check_date(doc))
            ws.cell(row=row_num, column=9, value=_export_check_number(doc))
            ws.cell(row=row_num, column=10, value=doc.created_at)
        
        # Автоподбор ширины колонок
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
        
        wb.save(filepath)
        
        logger.info(f"Exported {len(documents)} documents to Excel: {filepath}")
        
        return filepath
    
    def export_to_json(
        self,
        documents: List[Document],
        filename: Optional[str] = None
    ) -> Path:
        """
        Экспорт документов в JSON.
        
        Args:
            documents: Список документов
            filename: Имя файла (опционально)
            
        Returns:
            Путь к созданному файлу
        """
        if not filename:
            filename = f"documents_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        filepath = self.output_dir / filename
        
        # Конвертация документов в словари
        data = []
        for doc in documents:
            chk = _export_check_date(doc)
            doc_dict = {
                'document_id': doc.document_id,
                'file_name': _export_file_name(doc),
                'status': doc.status,
                'authenticity_status': doc.authenticity_status,
                'authenticity_score': float(doc.authenticity_score) if doc.authenticity_score else None,
                'bank_name': _export_bank_name(doc),
                'extracted_amount': float(doc.extracted_amount) if doc.extracted_amount else None,
                'check_date': chk.isoformat() if chk else None,
                'check_number': _export_check_number(doc),
                'created_at': doc.created_at.isoformat(),
                'extracted_data': doc.extracted_data,
                'metadata_analysis': doc.metadata_analysis
            }
            data.append(doc_dict)
        
        # Сохранение в JSON
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Exported {len(documents)} documents to JSON: {filepath}")
        
        return filepath
    
    def export(
        self,
        documents: List[Document],
        format: str,
        filename: Optional[str] = None
    ) -> Path:
        """
        Универсальный метод экспорта.
        
        Args:
            documents: Список документов
            format: Формат экспорта (csv, excel, json)
            filename: Имя файла (опционально)
            
        Returns:
            Путь к созданному файлу
        """
        format_lower = format.lower()
        
        if format_lower == 'csv':
            return self.export_to_csv(documents, filename)
        elif format_lower in ['excel', 'xlsx']:
            return self.export_to_excel(documents, filename)
        elif format_lower == 'json':
            return self.export_to_json(documents, filename)
        else:
            raise ValueError(f"Unsupported export format: {format}")

