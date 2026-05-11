"""
Асинхронный процессор PDF с улучшенной производительностью и таймаутами.
"""
import asyncio
import concurrent.futures
import time
from typing import Dict, Any, Optional, Tuple
from pathlib import Path
import logging

from src.utils.advanced_parser import AdvancedParser
from src.utils.caching_system import CacheManager
from src.monitoring.logging import get_logger

logger = get_logger(__name__)


class AsyncPDFProcessor:
    """Асинхронный процессор PDF с улучшенной производительностью."""
    
    def __init__(self, max_workers: int = 4, timeout: int = 90):
        self.max_workers = max_workers
        self.timeout = timeout
        self.cache = CacheManager()
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=max_workers)
        
        # Статистика обработки
        self.stats = {
            'total_processed': 0,
            'successful': 0,
            'timeouts': 0,
            'errors': 0,
            'avg_processing_time': 0.0
        }
    
    async def process_pdf_async(
        self, 
        file_path: str, 
        user_id: int,
        progress_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        Асинхронная обработка PDF с прогресс-индикаторами.
        
        Args:
            file_path: Путь к PDF файлу
            user_id: ID пользователя
            progress_callback: Функция для обновления прогресса
            
        Returns:
            Результат обработки PDF
        """
        start_time = time.time()
        
        try:
            # Проверяем кэш
            cache_key = f"pdf_result:{Path(file_path).name}:{user_id}"
            cached_result = await self.cache.get_async(cache_key)
            if cached_result:
                logger.info(f"PDF result found in cache: {file_path}")
                return cached_result
            
            # Этапы обработки
            stages = [
                ("Загрузка файла", 0.1),
                ("Извлечение текста", 0.3),
                ("Анализ данных", 0.5),
                ("ML-обработка", 0.8),
                ("Сохранение результата", 1.0)
            ]
            
            # Запускаем обработку в отдельном потоке
            loop = asyncio.get_event_loop()
            result = await asyncio.wait_for(
                loop.run_in_executor(
                    self.executor,
                    self._process_pdf_sync,
                    file_path,
                    user_id,
                    progress_callback,
                    stages
                ),
                timeout=self.timeout
            )
            
            # Сохраняем в кэш
            await self.cache.set_async(cache_key, result, ttl=3600)  # 1 час
            
            # Обновляем статистику
            processing_time = time.time() - start_time
            self._update_stats(True, processing_time)
            
            logger.info(f"PDF processed successfully: {file_path} in {processing_time:.2f}s")
            return result
            
        except asyncio.TimeoutError:
            self._update_stats(False, time.time() - start_time, timeout=True)
            logger.error(f"PDF processing timeout: {file_path}")
            return {
                'success': False,
                'error': 'timeout',
                'message': 'Превышено время обработки файла'
            }
        except Exception as e:
            self._update_stats(False, time.time() - start_time, error=True)
            logger.error(f"PDF processing error: {file_path}, error: {str(e)}")
            return {
                'success': False,
                'error': 'processing_error',
                'message': f'Ошибка обработки: {str(e)}'
            }
    
    def _process_pdf_sync(
        self, 
        file_path: str, 
        user_id: int,
        progress_callback: Optional[callable],
        stages: list
    ) -> Dict[str, Any]:
        """Синхронная обработка PDF с обновлением прогресса."""
        
        try:
            # Этап 1: Загрузка файла
            if progress_callback:
                progress_callback(stages[0][0], stages[0][1])
            
            parser = AdvancedParser()
            
            # Этап 2: Извлечение текста
            if progress_callback:
                progress_callback(stages[1][0], stages[1][1])
            
            extracted_data = parser.extract_data(file_path)
            
            # Этап 3: Анализ данных
            if progress_callback:
                progress_callback(stages[2][0], stages[2][1])
            
            # Этап 4: ML-обработка
            if progress_callback:
                progress_callback(stages[3][0], stages[3][1])
            
            # Имитируем ML-обработку (в реальности здесь будет вызов ML модели)
            ml_result = self._simulate_ml_processing(extracted_data)
            
            # Этап 5: Сохранение результата
            if progress_callback:
                progress_callback(stages[4][0], stages[4][1])
            
            result = {
                'success': True,
                'data': extracted_data,
                'ml_result': ml_result,
                'processing_time': time.time(),
                'user_id': user_id
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error in PDF processing: {str(e)}")
            raise
    
    def _simulate_ml_processing(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Имитация ML-обработки (заглушка)."""
        # В реальности здесь будет вызов ML модели
        time.sleep(0.1)  # Имитация времени обработки
        
        return {
            'authenticity': 'original',  # или 'fake'
            'confidence': 0.95,
            'model_version': '1.0'
        }
    
    def _update_stats(self, success: bool, processing_time: float, timeout: bool = False, error: bool = False):
        """Обновление статистики обработки."""
        self.stats['total_processed'] += 1
        
        if success:
            self.stats['successful'] += 1
        elif timeout:
            self.stats['timeouts'] += 1
        elif error:
            self.stats['errors'] += 1
        
        # Обновляем среднее время обработки
        if success:
            current_avg = self.stats['avg_processing_time']
            total_successful = self.stats['successful']
            self.stats['avg_processing_time'] = (
                (current_avg * (total_successful - 1) + processing_time) / total_successful
            )
    
    def get_stats(self) -> Dict[str, Any]:
        """Получение статистики обработки."""
        return self.stats.copy()
    
    def reset_stats(self):
        """Сброс статистики."""
        self.stats = {
            'total_processed': 0,
            'successful': 0,
            'timeouts': 0,
            'errors': 0,
            'avg_processing_time': 0.0
        }
    
    async def close(self):
        """Закрытие процессора и освобождение ресурсов."""
        self.executor.shutdown(wait=True)
        await self.cache.close()


# Глобальный экземпляр процессора
pdf_processor = AsyncPDFProcessor(max_workers=4, timeout=90)


async def process_pdf_with_progress(
    file_path: str, 
    user_id: int,
    progress_callback: Optional[callable] = None
) -> Dict[str, Any]:
    """
    Удобная функция для асинхронной обработки PDF.
    
    Args:
        file_path: Путь к PDF файлу
        user_id: ID пользователя
        progress_callback: Функция для обновления прогресса
        
    Returns:
        Результат обработки PDF
    """
    return await pdf_processor.process_pdf_async(file_path, user_id, progress_callback)


def get_processing_stats() -> Dict[str, Any]:
    """Получение статистики обработки PDF."""
    return pdf_processor.get_stats()


def reset_processing_stats():
    """Сброс статистики обработки PDF."""
    pdf_processor.reset_stats()
