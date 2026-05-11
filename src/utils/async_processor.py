# async_processor.py - Асинхронная обработка файлов
import asyncio
import json
import logging
import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import aiofiles
import aiohttp

logger = logging.getLogger(__name__)


class ProcessingStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ProcessingTask:
    """Задача обработки файла"""

    task_id: str
    file_path: str
    user_id: int
    company_id: int
    status: ProcessingStatus
    created_at: float
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    error_message: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    progress: float = 0.0


class AsyncFileProcessor:
    """Асинхронный процессор файлов"""

    def __init__(self, max_workers: int = 4, max_queue_size: int = 100):
        self.max_workers = max_workers
        self.max_queue_size = max_queue_size
        self.task_queue = asyncio.Queue(maxsize=max_queue_size)
        self.active_tasks: Dict[str, ProcessingTask] = {}
        self.completed_tasks: Dict[str, ProcessingTask] = {}
        self.workers = []
        self.is_running = False
        self.lock = asyncio.Lock()

        # Статистика
        self.stats = {
            "total_processed": 0,
            "successful": 0,
            "failed": 0,
            "average_processing_time": 0.0,
        }

    async def start(self):
        """Запускает процессор"""
        if self.is_running:
            return

        self.is_running = True

        # Запускаем воркеры
        for i in range(self.max_workers):
            worker = asyncio.create_task(self._worker(f"worker-{i}"))
            self.workers.append(worker)

        logger.info(f"AsyncFileProcessor started with {self.max_workers} workers")

    async def stop(self):
        """Останавливает процессор"""
        if not self.is_running:
            return

        self.is_running = False

        # Отменяем все воркеры
        for worker in self.workers:
            worker.cancel()

        # Ждем завершения
        await asyncio.gather(*self.workers, return_exceptions=True)
        self.workers.clear()

        logger.info("AsyncFileProcessor stopped")

    async def _worker(self, worker_name: str):
        """Воркер для обработки задач"""
        logger.info(f"Worker {worker_name} started")

        while self.is_running:
            try:
                # Получаем задачу из очереди
                task = await asyncio.wait_for(self.task_queue.get(), timeout=1.0)

                logger.info(f"Worker {worker_name} processing task {task.task_id}")

                # Обрабатываем задачу
                await self._process_task(task)

            except asyncio.TimeoutError:
                # Таймаут - продолжаем работу
                continue
            except Exception as e:
                logger.error(f"Worker {worker_name} error: {e}")
                await asyncio.sleep(1)

        logger.info(f"Worker {worker_name} stopped")

    async def _process_task(self, task: ProcessingTask):
        """Обрабатывает задачу"""
        async with self.lock:
            task.status = ProcessingStatus.PROCESSING
            task.started_at = time.time()
            self.active_tasks[task.task_id] = task

        try:
            # Обрабатываем файл в отдельном потоке
            loop = asyncio.get_event_loop()
            with ThreadPoolExecutor() as executor:
                result = await loop.run_in_executor(
                    executor, self._process_file_sync, task.file_path
                )

            # Обновляем статус
            async with self.lock:
                task.status = ProcessingStatus.COMPLETED
                task.completed_at = time.time()
                task.result = result
                task.progress = 100.0

                # Перемещаем в завершенные
                self.completed_tasks[task.task_id] = task
                if task.task_id in self.active_tasks:
                    del self.active_tasks[task.task_id]

                # Обновляем статистику
                self._update_stats(task)

            logger.info(f"Task {task.task_id} completed successfully")

        except Exception as e:
            # Обрабатываем ошибку
            async with self.lock:
                task.status = ProcessingStatus.FAILED
                task.completed_at = time.time()
                task.error_message = str(e)

                self.completed_tasks[task.task_id] = task
                if task.task_id in self.active_tasks:
                    del self.active_tasks[task.task_id]

                self.stats["failed"] += 1

            logger.error(f"Task {task.task_id} failed: {e}")

    def _process_file_sync(self, file_path: str) -> Dict[str, Any]:
        """Синхронная обработка файла (выполняется в отдельном потоке)"""
        try:
            # Импортируем здесь, чтобы избежать циклических импортов
            from src.parsers.advanced_parser import extract_features_and_verdicts

            # Обрабатываем файл
            fields, metadata, features, verdicts = extract_features_and_verdicts(
                file_path
            )

            return {
                "fields": fields,
                "metadata": metadata,
                "features": features,
                "verdicts": verdicts,
                "processing_time": time.time(),
            }

        except Exception as e:
            logger.error(f"Error processing file {file_path}: {e}")
            raise

    def _update_stats(self, task: ProcessingTask):
        """Обновляет статистику"""
        self.stats["total_processed"] += 1
        self.stats["successful"] += 1

        if task.started_at and task.completed_at:
            processing_time = task.completed_at - task.started_at

            # Обновляем среднее время обработки
            total_time = self.stats["average_processing_time"] * (
                self.stats["successful"] - 1
            )
            self.stats["average_processing_time"] = (
                total_time + processing_time
            ) / self.stats["successful"]

    async def submit_task(self, file_path: str, user_id: int, company_id: int) -> str:
        """Добавляет задачу в очередь"""
        task_id = f"task_{int(time.time() * 1000)}_{user_id}"

        task = ProcessingTask(
            task_id=task_id,
            file_path=file_path,
            user_id=user_id,
            company_id=company_id,
            status=ProcessingStatus.PENDING,
            created_at=time.time(),
        )

        try:
            await self.task_queue.put(task)
            logger.info(f"Task {task_id} submitted for processing")
            return task_id
        except asyncio.QueueFull:
            raise Exception("Processing queue is full")

    async def get_task_status(self, task_id: str) -> Optional[ProcessingTask]:
        """Получает статус задачи"""
        async with self.lock:
            # Ищем в активных задачах
            if task_id in self.active_tasks:
                return self.active_tasks[task_id]

            # Ищем в завершенных задачах
            if task_id in self.completed_tasks:
                return self.completed_tasks[task_id]

            return None

    async def cancel_task(self, task_id: str) -> bool:
        """Отменяет задачу"""
        async with self.lock:
            if task_id in self.active_tasks:
                task = self.active_tasks[task_id]
                task.status = ProcessingStatus.CANCELLED
                task.completed_at = time.time()

                self.completed_tasks[task_id] = task
                del self.active_tasks[task_id]

                logger.info(f"Task {task_id} cancelled")
                return True

            return False

    def get_stats(self) -> Dict[str, Any]:
        """Получает статистику процессора"""
        return {
            **self.stats,
            "active_tasks": len(self.active_tasks),
            "completed_tasks": len(self.completed_tasks),
            "queue_size": self.task_queue.qsize(),
            "is_running": self.is_running,
        }

    async def cleanup_old_tasks(self, max_age_hours: int = 24):
        """Очищает старые задачи"""
        current_time = time.time()
        max_age_seconds = max_age_hours * 3600

        async with self.lock:
            tasks_to_remove = []

            for task_id, task in self.completed_tasks.items():
                if current_time - task.created_at > max_age_seconds:
                    tasks_to_remove.append(task_id)

            for task_id in tasks_to_remove:
                del self.completed_tasks[task_id]

            logger.info(f"Cleaned up {len(tasks_to_remove)} old tasks")


# Глобальный процессор
file_processor = AsyncFileProcessor(max_workers=4, max_queue_size=100)


class AsyncProcessingManager:
    """Менеджер асинхронной обработки"""

    def __init__(self):
        self.processor = file_processor
        self.startup_task = None

    async def start(self):
        """Запускает менеджер"""
        if self.startup_task is None or self.startup_task.done():
            self.startup_task = asyncio.create_task(self.processor.start())
            await self.startup_task

    async def stop(self):
        """Останавливает менеджер"""
        await self.processor.stop()

    async def process_file(self, file_path: str, user_id: int, company_id: int) -> str:
        """Обрабатывает файл асинхронно"""
        return await self.processor.submit_task(file_path, user_id, company_id)

    async def get_processing_status(self, task_id: str) -> Optional[ProcessingTask]:
        """Получает статус обработки"""
        return await self.processor.get_task_status(task_id)

    async def cancel_processing(self, task_id: str) -> bool:
        """Отменяет обработку"""
        return await self.processor.cancel_task(task_id)

    def get_processing_stats(self) -> Dict[str, Any]:
        """Получает статистику обработки"""
        return self.processor.get_stats()


# Глобальный менеджер
processing_manager = AsyncProcessingManager()


# Интеграция с Flask
class AsyncFlaskIntegration:
    """Интеграция асинхронной обработки с Flask"""

    def __init__(self, app=None):
        self.app = app
        self.background_tasks = set()

    def init_app(self, app):
        """Инициализирует интеграцию с Flask"""
        self.app = app

        # Запускаем процессор при старте приложения
        @app.before_first_request
        async def startup():
            await processing_manager.start()

        # Очищаем старые задачи при завершении
        @app.teardown_appcontext
        async def cleanup():
            await processing_manager.stop()

    async def process_file_async(
        self, file_path: str, user_id: int, company_id: int
    ) -> str:
        """Обрабатывает файл асинхронно"""
        return await processing_manager.process_file(file_path, user_id, company_id)

    async def get_task_status(self, task_id: str) -> Optional[ProcessingTask]:
        """Получает статус задачи"""
        return await processing_manager.get_processing_status(task_id)


# Функции для интеграции с существующим кодом
def setup_async_processing(app):
    """Настраивает асинхронную обработку для Flask приложения"""
    integration = AsyncFlaskIntegration()
    integration.init_app(app)
    return integration


async def process_uploaded_file(file_path: str, user_id: int, company_id: int) -> str:
    """Обрабатывает загруженный файл асинхронно"""
    return await processing_manager.process_file(file_path, user_id, company_id)


async def get_file_processing_status(task_id: str) -> Optional[ProcessingTask]:
    """Получает статус обработки файла"""
    return await processing_manager.get_processing_status(task_id)


# WebSocket поддержка для реального времени
class ProcessingWebSocket:
    """WebSocket для отслеживания обработки в реальном времени"""

    def __init__(self):
        self.connections = set()

    async def connect(self, websocket):
        """Подключает WebSocket"""
        self.connections.add(websocket)
        try:
            await websocket.wait_closed()
        finally:
            self.connections.remove(websocket)

    async def send_progress(self, task_id: str, progress: float, status: str):
        """Отправляет прогресс обработки"""
        message = {
            "type": "processing_update",
            "task_id": task_id,
            "progress": progress,
            "status": status,
            "timestamp": time.time(),
        }

        # Отправляем всем подключенным клиентам
        for connection in self.connections.copy():
            try:
                await connection.send(json.dumps(message))
            except:
                self.connections.remove(connection)


# Глобальный WebSocket менеджер
processing_websocket = ProcessingWebSocket()
