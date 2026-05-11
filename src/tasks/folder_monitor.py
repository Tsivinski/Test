"""
Периодическая задача для мониторинга папки uploads/ и автоматической обработки новых чеков
"""
import os
import json
import logging
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

# Optional Celery imports
try:
    from celery import current_app
    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False
    current_app = None

# Try to import task decorator
try:
    from src.celery_app import task
    if task is None:
        raise AttributeError("task is None")
except (ImportError, AttributeError):
    def task(*args, **kwargs):
        def decorator(func):
            return func
        if args and callable(args[0]):
            return args[0]
        return decorator
    CELERY_AVAILABLE = False

from src.monitoring.logging import get_logger
from src.ml.enhanced_ai_analyzer import EnhancedAIAnalyzer
from src.db import get_conn, save_check, get_placeholder
from src.config import DB_TYPE, UPLOADS_DIR
from src.utils.paths import get_uploads_path

logger = get_logger(__name__)


@task(bind=True, max_retries=3, default_retry_delay=60)
def monitor_uploads_folder(self):
    """
    Периодическая задача для мониторинга папки uploads/ и обработки новых чеков
    
    Выполняется каждую минуту через Celery Beat
    """
    try:
        logger.info("🔍 Начинаю мониторинг папки uploads/")
        
        uploads_dir = Path(UPLOADS_DIR)
        if not uploads_dir.exists():
            logger.warning(f"Папка {uploads_dir} не существует")
            uploads_dir.mkdir(parents=True, exist_ok=True)
            return {"processed": 0, "skipped": 0, "errors": 0}
        
        # Получаем список уже обработанных файлов из БД
        conn = get_conn()
        cur = conn.cursor()
        ph = get_placeholder()
        
        if DB_TYPE == 'postgresql':
            cur.execute("SELECT DISTINCT filename FROM checks WHERE filename IS NOT NULL")
        else:
            cur.execute("SELECT DISTINCT filename FROM checks WHERE filename IS NOT NULL")
        
        processed_files = {row[0] for row in cur.fetchall()}
        conn.close()
        
        logger.info(f"📊 Найдено {len(processed_files)} обработанных файлов в БД")
        
        # Находим новые PDF файлы
        pdf_files = list(uploads_dir.glob("*.pdf"))
        new_files = [f for f in pdf_files if f.name not in processed_files]
        
        if not new_files:
            logger.info("✅ Новых файлов не найдено")
            return {"processed": 0, "skipped": 0, "errors": 0}
        
        logger.info(f"📄 Найдено {len(new_files)} новых PDF файлов для обработки")
        
        # Инициализируем анализатор
        analyzer = EnhancedAIAnalyzer()
        
        # Получаем или создаем компанию "Автоматическая обработка"
        conn = get_conn()
        cur = conn.cursor()
        company_name = "Автоматическая обработка"
        
        if DB_TYPE == 'postgresql':
            cur.execute("SELECT id FROM companies WHERE name = %s", (company_name,))
        else:
            cur.execute("SELECT id FROM companies WHERE name = ?", (company_name,))
        company_result = cur.fetchone()
        
        if company_result:
            company_id = company_result[0]
        else:
            # Создаем компанию
            if DB_TYPE == 'postgresql':
                cur.execute(
                    "INSERT INTO companies (name, created_at) VALUES (%s, %s) RETURNING id",
                    (company_name, datetime.now().isoformat())
                )
            else:
                cur.execute(
                    "INSERT INTO companies (name, created_at) VALUES (?, ?)",
                    (company_name, datetime.now().isoformat())
                )
                cur.execute("SELECT last_insert_rowid()")
            company_id = cur.fetchone()[0] if DB_TYPE == 'postgresql' else cur.fetchone()[0]
            conn.commit()
            logger.info(f"✅ Создана компания '{company_name}' (ID: {company_id})")
        
        # Получаем или создаем пользователя для автоматической обработки
        auto_telegram_id = -3  # Уникальный ID для автоматической обработки
        if DB_TYPE == 'postgresql':
            cur.execute("SELECT id FROM users WHERE telegram_id = %s", (auto_telegram_id,))
        else:
            cur.execute("SELECT id FROM users WHERE telegram_id = ?", (auto_telegram_id,))
        user_result = cur.fetchone()
        
        if user_result:
            user_id = user_result[0]
        else:
            # Создаем пользователя
            if DB_TYPE == 'postgresql':
                cur.execute(
                    "INSERT INTO users (telegram_id, first_name, last_name, company_id, created_at) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                    (auto_telegram_id, "Автоматическая", "Обработка", company_id, datetime.now().isoformat())
                )
            else:
                cur.execute(
                    "INSERT INTO users (telegram_id, first_name, last_name, company_id, created_at) VALUES (?, ?, ?, ?, ?)",
                    (auto_telegram_id, "Автоматическая", "Обработка", company_id, datetime.now().isoformat())
                )
                cur.execute("SELECT last_insert_rowid()")
            user_id = cur.fetchone()[0] if DB_TYPE == 'postgresql' else cur.fetchone()[0]
            conn.commit()
            logger.info(f"✅ Создан пользователь для автоматической обработки (ID: {user_id})")
        
        conn.close()
        
        # Обрабатываем каждый новый файл
        processed = 0
        skipped = 0
        errors = 0
        
        for pdf_file in new_files:
            try:
                logger.info(f"🔄 Обрабатываю: {pdf_file.name}")
                
                # Полный ИИ анализ
                result = analyzer.analyze_check(str(pdf_file))
                
                if "error" in result:
                    logger.error(f"❌ Ошибка анализа {pdf_file.name}: {result['error']}")
                    errors += 1
                    continue
                
                # Извлекаем данные из результата анализа
                basic_analysis = result.get("basic_analysis", {})
                ai_predictions = result.get("ai_predictions", {})
                
                # Банк (обязательно)
                bank = ai_predictions.get("bank") or basic_analysis.get("fields", {}).get("issuer_bank") or "Неизвестно"
                
                # Уверенность
                bank_confidence = ai_predictions.get("bank_confidence", 0.0)
                
                # Статус подлинности (обязательно)
                authenticity = result.get("authenticity", "Неизвестно")
                
                # Вердикты (список проблем)
                verdicts = result.get("verdicts", [])
                
                # Основные поля
                fields = basic_analysis.get("fields", {})
                metadata = basic_analysis.get("metadata", {})
                features = basic_analysis.get("ml_features", {})
                
                # Сумма, дата, время (обязательно)
                amount = fields.get("amount", "Не указана")
                date_str = fields.get("date_str") or fields.get("date", "Не указана")
                time_str = fields.get("time_str") or fields.get("time", "Не указано")
                status_operation = fields.get("status_operation") or fields.get("status", "Не указан")
                
                # Сохраняем в БД
                check_id = save_check(
                    company_id=company_id,
                    user_id=user_id,
                    filename=pdf_file.name,
                    file_path=str(pdf_file),
                    issuer_bank=bank,
                    status_operation=status_operation,
                    date_str=date_str,
                    time_str=time_str,
                    authenticity=authenticity,
                    probability=bank_confidence,
                    verdicts=verdicts,
                    metadata=metadata,
                    features=features,
                    operation_dt=fields.get("operation_dt")
                )
                
                processed += 1
                logger.info(
                    f"✅ Обработан: {pdf_file.name} "
                    f"(ID: {check_id}, Банк: {bank}, Подлинность: {authenticity}, "
                    f"Уверенность: {bank_confidence:.2%})"
                )
                
            except Exception as e:
                errors += 1
                logger.error(f"❌ Ошибка обработки {pdf_file.name}: {e}", exc_info=True)
                continue
        
        logger.info(
            f"🎉 Мониторинг завершен: обработано {processed}, "
            f"пропущено {skipped}, ошибок {errors}"
        )
        
        return {
            "processed": processed,
            "skipped": skipped,
            "errors": errors,
            "total_new_files": len(new_files)
        }
        
    except Exception as e:
        logger.error(f"Критическая ошибка в monitor_uploads_folder: {e}", exc_info=True)
        
        # Retry если возможно
        if self.request.retries < self.max_retries:
            logger.info(f"Повторная попытка (попытка {self.request.retries + 1})")
            raise self.retry(countdown=60)
        
        raise


@task(bind=True)
def process_single_file(self, file_path: str, company_id: int = None, user_id: int = None):
    """
    Обработка одного файла с полным ИИ анализом
    
    Args:
        file_path: Путь к PDF файлу
        company_id: ID компании (опционально, создаст автоматически)
        user_id: ID пользователя (опционально, создаст автоматически)
    """
    try:
        logger.info(f"🔄 Обрабатываю файл: {file_path}")
        
        pdf_file = Path(file_path)
        if not pdf_file.exists():
            raise FileNotFoundError(f"Файл не найден: {file_path}")
        
        # Полный ИИ анализ
        analyzer = EnhancedAIAnalyzer()
        result = analyzer.analyze_check(str(pdf_file))
        
        if "error" in result:
            raise Exception(f"Ошибка анализа: {result['error']}")
        
        # Извлекаем данные
        basic_analysis = result.get("basic_analysis", {})
        ai_predictions = result.get("ai_predictions", {})
        
        bank = ai_predictions.get("bank") or basic_analysis.get("fields", {}).get("issuer_bank") or "Неизвестно"
        bank_confidence = ai_predictions.get("bank_confidence", 0.0)
        authenticity = result.get("authenticity", "Неизвестно")
        verdicts = result.get("verdicts", [])
        
        fields = basic_analysis.get("fields", {})
        metadata = basic_analysis.get("metadata", {})
        features = basic_analysis.get("ml_features", {})
        
        amount = fields.get("amount", "Не указана")
        date_str = fields.get("date_str") or fields.get("date", "Не указана")
        time_str = fields.get("time_str") or fields.get("time", "Не указано")
        status_operation = fields.get("status_operation") or fields.get("status", "Не указан")
        
        # Если company_id и user_id не указаны, используем автоматические
        if not company_id or not user_id:
            conn = get_conn()
            cur = conn.cursor()
            company_name = "Автоматическая обработка"
            
            if DB_TYPE == 'postgresql':
                cur.execute("SELECT id FROM companies WHERE name = %s", (company_name,))
            else:
                cur.execute("SELECT id FROM companies WHERE name = ?", (company_name,))
            company_result = cur.fetchone()
            
            if company_result:
                company_id = company_result[0]
            else:
                if DB_TYPE == 'postgresql':
                    cur.execute(
                        "INSERT INTO companies (name, created_at) VALUES (%s, %s) RETURNING id",
                        (company_name, datetime.now().isoformat())
                    )
                else:
                    cur.execute(
                        "INSERT INTO companies (name, created_at) VALUES (?, ?)",
                        (company_name, datetime.now().isoformat())
                    )
                    cur.execute("SELECT last_insert_rowid()")
                company_id = cur.fetchone()[0] if DB_TYPE == 'postgresql' else cur.fetchone()[0]
                conn.commit()
            
            auto_telegram_id = -3
            if DB_TYPE == 'postgresql':
                cur.execute("SELECT id FROM users WHERE telegram_id = %s", (auto_telegram_id,))
            else:
                cur.execute("SELECT id FROM users WHERE telegram_id = ?", (auto_telegram_id,))
            user_result = cur.fetchone()
            
            if user_result:
                user_id = user_result[0]
            else:
                if DB_TYPE == 'postgresql':
                    cur.execute(
                        "INSERT INTO users (telegram_id, first_name, last_name, company_id, created_at) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                        (auto_telegram_id, "Автоматическая", "Обработка", company_id, datetime.now().isoformat())
                    )
                else:
                    cur.execute(
                        "INSERT INTO users (telegram_id, first_name, last_name, company_id, created_at) VALUES (?, ?, ?, ?, ?)",
                        (auto_telegram_id, "Автоматическая", "Обработка", company_id, datetime.now().isoformat())
                    )
                    cur.execute("SELECT last_insert_rowid()")
                user_id = cur.fetchone()[0] if DB_TYPE == 'postgresql' else cur.fetchone()[0]
                conn.commit()
            
            conn.close()
        
        # Сохраняем в БД
        check_id = save_check(
            company_id=company_id,
            user_id=user_id,
            filename=pdf_file.name,
            file_path=str(pdf_file),
            issuer_bank=bank,
            status_operation=status_operation,
            date_str=date_str,
            time_str=time_str,
            authenticity=authenticity,
            probability=bank_confidence,
            verdicts=verdicts,
            metadata=metadata,
            features=features,
            operation_dt=fields.get("operation_dt")
        )
        
        logger.info(
            f"✅ Файл обработан: {pdf_file.name} "
            f"(ID: {check_id}, Банк: {bank}, Подлинность: {authenticity})"
        )
        
        return {
            "success": True,
            "check_id": check_id,
            "bank": bank,
            "authenticity": authenticity,
            "confidence": bank_confidence,
            "amount": amount,
            "date": date_str,
            "time": time_str
        }
        
    except Exception as e:
        logger.error(f"Ошибка обработки файла {file_path}: {e}", exc_info=True)
        raise

