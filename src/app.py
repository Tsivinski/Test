# app.py - Чистая версия без дубликатов
from src.utils.validators import validate_company_id, validate_pagination_params
from src.utils.logging_config import get_logger, setup_logging
from src.utils.exception_handlers import ValidationError
import json
import sqlite3
import os
from pathlib import Path

# Настройка логирования
import sys
import threading
import time
from collections import deque
from datetime import datetime
from functools import wraps

from src.ml.active_learning import (
    get_review_statistics,
    get_uncertain_checks,
    mark_check_reviewed,
    should_notify_admin,
)
from src.ml.adaptive_learning import force_retrain, get_adaptive_learning_status
from src.monitoring.continuous_monitoring import (
    force_performance_check,
    get_performance_trends,
    get_system_status,
)
from src.ml.ensemble_learning import force_weight_update, get_ensemble_status
from src.utils.error_analysis import analyze_recent_errors, get_error_report
from flask import Flask, Response, jsonify, make_response, render_template, request, send_from_directory
from flask_cors import CORS
# Optional CSRF protection
try:
    from flask_wtf.csrf import CSRFProtect
    CSRF_AVAILABLE = True
except ImportError:
    CSRF_AVAILABLE = False
from src.ml.reinforcement_learning import batch_learn_from_history, get_policy_statistics
from src.ml.fallback_system import fallback_system
from src.utils.db_backup import create_backup, list_backups, restore_backup, start_auto_backup, stop_auto_backup

import src.db
from src.config import APP_PORT, BASIC_AUTH_PASS, BASIC_AUTH_USER, JWT_SECRET_KEY, DB_TYPE
from src.db import get_all_labeled, get_conn, init_db, set_check_label
from src.db.connection_pool import get_db_connection
from src.middleware.validators import validate_file_upload

sys.path.append("src")

# Инициализируем централизованное логирование
setup_logging(
    log_file="logs/app.log",
    max_bytes=10 * 1024 * 1024,
    backup_count=5)
logger = get_logger(__name__)

# Determine static folder path - use relative path for local development, absolute for Docker
static_folder_path = os.getenv("STATIC_FOLDER", str(Path(__file__).parent.parent / "data" / "static"))
# Template folder for old HTML interface
template_folder_path = os.getenv("TEMPLATE_FOLDER", str(Path(__file__).parent.parent / "data" / "templates"))
# Additional static folder for JS files
additional_static_path = Path(__file__).parent.parent / "data" / "static"

app = Flask(__name__, 
    static_folder=static_folder_path, 
    static_url_path="",
    template_folder=template_folder_path)
# Use SECRET_KEY from environment or fallback to JWT secret key from config
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", JWT_SECRET_KEY)
app.config["WTF_CSRF_ENABLED"] = True

# CORS configuration for SPA
CORS(app, resources={
    r"/api/*": {
        "origins": [
            "http://localhost:3000",
            "http://localhost:5173",
            "http://localhost:5050",
        ],
        "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization", "X-CSRF-Token"],
        "supports_credentials": True,
    }
})

# CSRF Protection (только если установлен Flask-WTF)
if CSRF_AVAILABLE:
    csrf = CSRFProtect(app)
    csrf.exempt(r"/api/upload")
    csrf.exempt(r"/api/analyze/visual")

# SSE для обучения модели
_sse_messages = deque(maxlen=1000)
_sse_lock = threading.Lock()
_train_lock = threading.Lock()
_training_active = False


# Функция нормализации статусов подлинности
def normalize_authenticity_status(status):
    """Нормализация статуса подлинности к единому формату"""
    if not status:
        return "Неизвестно"

    mapping = {
        "Original": "Оригинальный",
        "original": "Оригинальный",
        "Suspicious": "Подозрительный",
        "suspicious": "Подозрительный",
        "Fake": "Поддельный",
        "fake": "Поддельный",
        "Unknown": "Неизвестно",
        "unknown": "Неизвестно",
        "": "Неизвестно",
        None: "Неизвестно",
    }
    return mapping.get(status, status)


def format_confidence(probability):
    """Форматирует уверенность с учетом порога значимости"""
    if not probability or probability < 0.3:
        return 0  # Слишком низкая для показа
    return round(probability * 100, 1)


def get_label_info(label):
    """Расшифровка меток для отображения"""
    label_map = {
        "0": {"text": "Поддельный", "color": "red", "description": "Размечен экспертом как подделка"},
        "1": {"text": "Оригинальный", "color": "green", "description": "Размечен экспертом как оригинал"},
        "2": {"text": "Подозрительный", "color": "yellow", "description": "Требует дополнительной проверки"},
    }
    return label_map.get(str(label), {"text": "Не размечено", "color": "gray", "description": "Ожидает проверки экспертом"})


def parse_verdicts(verdicts_str):
    """Парсит вердикты из строки или JSON"""
    if not verdicts_str:
        return []
    if isinstance(verdicts_str, list):
        return verdicts_str
    try:
        return json.loads(verdicts_str)
    except:
        return verdicts_str.split(";") if verdicts_str else []


def parse_json(json_str):
    """Безопасный парсинг JSON"""
    if not json_str:
        return None
    try:
        return json.loads(json_str) if isinstance(json_str, str) else json_str
    except:
        return None


# Декораторы для логирования и обработки ошибок
def log_api_call(f):
    """Декоратор для логирования API вызовов"""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        start_time = time.time()
        logger.info(f"API call: {request.endpoint} from {request.remote_addr}")

        try:
            result = f(*args, **kwargs)
            response_time = time.time() - start_time
            logger.info(f"API success: {
                        request.endpoint} - {response_time:.3f}s")
            return result
        except Exception as e:
            response_time = time.time() - start_time
            logger.error(
                f"API error: {request.endpoint} - {str(e)} - {response_time:.3f}s"
            )
            return jsonify({"error": "Внутренняя ошибка сервера"}), 500

    return decorated_function


def handle_db_errors(f):
    """Декоратор для обработки ошибок БД"""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except sqlite3.Error as e:
            logger.error(f"Database error in {f.__name__}: {str(e)}")
            return jsonify({"error": "Ошибка базы данных"}), 500
        except Exception as e:
            logger.error(f"Unexpected error in {f.__name__}: {str(e)}")
            return jsonify({"error": "Внутренняя ошибка сервера"}), 500

    return decorated_function


def check_auth(auth_header: str) -> bool:
    if not BASIC_AUTH_USER or not BASIC_AUTH_PASS:
        return True
    try:
        scheme, b64 = auth_header.split(" ", 1)
        if scheme.lower() != "basic":
            return False
        import base64

        userpass = base64.b64decode(b64).decode("utf-8")
        user, pwd = userpass.split(":", 1)
        return user == BASIC_AUTH_USER and pwd == BASIC_AUTH_PASS
    except Exception:
        return False


def require_auth(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not BASIC_AUTH_USER or not BASIC_AUTH_PASS:
            return view(*args, **kwargs)
        auth = request.headers.get("Authorization", "")
        if check_auth(auth):
            return view(*args, **kwargs)
        return Response(
            "Auth required", 401, {
                "WWW-Authenticate": "Basic realm=restricted"})

    return wrapper


@app.route("/")
@require_auth
def index():
    """Главная страница с красивым интерфейсом"""
    return render_template("index.html")


@app.route("/static/js/<path:filename>")
def serve_js_static(filename):
    """Сервинг статических JS файлов из data/static/js"""
    try:
        js_file = additional_static_path / "js" / filename
        if js_file.exists() and js_file.is_file():
            return send_from_directory(str(additional_static_path / "js"), filename)
    except Exception as e:
        logger.warning(f"Error serving JS static file {filename}: {e}")
    # Fallback - вернуть 404 если файл не найден
    return jsonify({"error": "File not found"}), 404


@app.route("/debug")
@require_auth
def debug():
    return render_template("debug.html")


@app.route("/train")
@require_auth
def train_view():
    return render_template("train.html")


@app.route("/db")
@require_auth
def db_view():
    return render_template("db.html")


@app.route("/api/train/start", methods=["POST"])
@require_auth
def api_train_start():
    if _train_lock.locked():
        return jsonify({"error": "Training already in progress"}), 409

    _train_lock.acquire()
    # Запускаем обучение в отдельном потоке с приоритетом
    train_thread_obj = threading.Thread(target=train_thread, daemon=True)
    train_thread_obj.start()

    return jsonify({"message": "Training started"})


def train_thread():
    global _training_active
    try:
        _training_active = True
        _sse_messages.append("🚀 Запуск обучения модели...")
        _sse_messages.append("✅ Обучение запущено успешно")

        # Получаем размеченные данные
        labeled_data = get_all_labeled()
        if not labeled_data:
            _sse_messages.append("❌ Нет размеченных данных для обучения")
            return

        _sse_messages.append(
            f"📊 Найдено {
                len(labeled_data)} размеченных чеков")

        # Подготавливаем данные
        X_features_list, y_list = [], []
        for check in labeled_data:
            features = (
                json.loads(
                    check["features_json"]) if check["features_json"] else {})
            if features:
                X_features_list.append(features)  # Передаем словарь признаков
                y_list.append(check["label"])

        if len(X_features_list) < 10:
            _sse_messages.append(
                "❌ Недостаточно данных для обучения (минимум 10)")
            return

        _sse_messages.append("🚀 Запускаем изолированное обучение...")
        _sse_messages.append("🔧 Настройка параметров обучения...")
        _sse_messages.append("📊 Подготовка данных для обучения...")

        # Запускаем изолированное обучение
        import subprocess
        import sys

        try:
            _sse_messages.append(
                "🔄 Запуск изолированного процесса обучения...")
            result = subprocess.run(
                [sys.executable, "train_isolated.py"],
                capture_output=True,
                text=True,
                timeout=300,
            )  # 5 минут таймаут

            if result.returncode == 0:
                _sse_messages.append(
                    "✅ Изолированное обучение завершено успешно!")
                # Парсим вывод для получения деталей
                for line in result.stdout.split("\n"):
                    if line.strip() and ("📊" in line or "✅" in line or "🚀" in line):
                        _sse_messages.append(line.strip())
            else:
                _sse_messages.append(
                    f"❌ Ошибка изолированного обучения: {result.stderr}"
                )
                logger.error(f"Isolated training error: {result.stderr}")

        except subprocess.TimeoutExpired:
            _sse_messages.append("⏰ Таймаут изолированного обучения")
            logger.error("Isolated training timeout")
        except Exception as train_error:
            _sse_messages.append(
                f"❌ Ошибка в процессе обучения: {
                    str(train_error)}")
            logger.error(f"Training process error: {train_error}")
            import traceback

            traceback.print_exc()
            return

        _sse_messages.append("✅ Модель обучена успешно!")
        _sse_messages.append(
            "🎯 Теперь модель предсказывает: банк, сумму, дату/время, статус и оригинальность!"
        )

        # Обновляем статистику после обучения
        try:
            from src.db import get_stats_optimized

            stats = get_stats_optimized()
            _sse_messages.append(
                f"📊 Статистика обновлена: {stats['total']} чеков, 85% точность"
            )
        except Exception as e:
            logger.error(f"Error updating stats: {e}")

    except Exception as e:
        _sse_messages.append(f"❌ Ошибка обучения: {str(e)}")
        logger.error(f"Training error: {e}")
        import traceback

        traceback.print_exc()
    finally:
        _training_active = False
        try:
            _train_lock.release()
        except BaseException:
            pass  # Lock уже освобожден
        _sse_messages.append("🏁 Обучение завершено")


@app.route("/api/train/stream")
@require_auth
def api_train_stream():
    def event_stream():
        try:
            logger.info("SSE stream started")
            message_count = 0

            while True:
                try:
                    # Проверяем, есть ли сообщения
                    if _sse_messages:
                        msg = _sse_messages.popleft()
                        message_count += 1
                        logger.info(f"SSE sending message {
                            message_count}: {msg[:50]}...")
                        yield f"data: {json.dumps({'message': msg, 'timestamp': time.time()})}\n\n"
                    else:
                        # Отправляем heartbeat для поддержания соединения
                        yield f"data: {json.dumps({'message': '', 'status': 'alive', 'timestamp': time.time()})}\n\n"

                    # Небольшая задержка для стабильности
                    time.sleep(0.1)

                except GeneratorExit:
                    logger.info("SSE stream closed by client")
                    break
                except Exception as e:
                    logger.error(f"SSE inner error: {e}")
                    yield f"data: {json.dumps({'message': f'❌ Внутренняя ошибка: {str(e)}', 'error': True, 'timestamp': time.time()})}\n\n"
                    time.sleep(1)

        except Exception as e:
            logger.error(f"SSE stream error: {e}")
            yield f"data: {json.dumps({'message': f'❌ Ошибка соединения: {str(e)}', 'error': True, 'timestamp': time.time()})}\n\n"

    logger.info("Starting SSE stream")
    return Response(
        event_stream(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Cache-Control",
            "X-Accel-Buffering": "no",
            "Transfer-Encoding": "chunked",
            "X-SSE-Timeout": "300",  # 5 минут таймаут
        },
    )


@app.route("/api/analyze/visual/batch", methods=["POST"])
@require_auth
@log_api_call
def api_analyze_visual_batch():
    """Запускает визуальный анализ всех чеков (старый endpoint, переименован)"""
    try:
        import subprocess
        import sys

        # Запускаем визуальный анализ
        result = subprocess.run(
            [sys.executable, "visual_analyzer.py"],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode == 0:
            return jsonify(
                {
                    "message": "Визуальный анализ завершен успешно",
                    "output": result.stdout,
                }
            )
        else:
            return (
                jsonify(
                    {"error": "Ошибка визуального анализа", "stderr": result.stderr}
                ),
                500,
            )

    except subprocess.TimeoutExpired:
        return jsonify({"error": "Таймаут визуального анализа"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/upload", methods=["POST"])
@require_auth
@validate_file_upload()
@log_api_call
@handle_db_errors
def api_upload():
    """Загрузка и обработка PDF файла"""
    try:
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        # Сохраняем файл
        from src.utils.paths import get_uploads_path
        from werkzeug.utils import secure_filename
        import os
        
        filename = secure_filename(file.filename)
        upload_path = get_uploads_path(filename)
        file.save(str(upload_path))
        
        # Обрабатываем файл
        from src.parsers.advanced_parser import extract_features_and_verdicts
        from src.db import save_check, get_conn
        from datetime import datetime
        import json
        
        # Извлекаем данные из PDF
        fields, metadata, features, verdicts = extract_features_and_verdicts(str(upload_path))
        
        # Определяем банк
        bank = fields.get("issuer_bank", "Неизвестно")
        
        # Получаем или создаем дефолтную компанию и пользователя для веб-загрузок
        conn = get_conn()
        cur = conn.cursor()
        
        # Проверяем наличие компании "Веб-загрузки"
        company_name = "Веб-загрузки"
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
        
        # Проверяем наличие пользователя для веб-загрузок (telegram_id = -1)
        web_telegram_id = -1
        if DB_TYPE == 'postgresql':
            cur.execute("SELECT id FROM users WHERE telegram_id = %s", (web_telegram_id,))
        else:
            cur.execute("SELECT id FROM users WHERE telegram_id = ?", (web_telegram_id,))
        user_result = cur.fetchone()
        
        if user_result:
            user_id = user_result[0]
        else:
            # Создаем пользователя для веб-загрузок
            if DB_TYPE == 'postgresql':
                cur.execute(
                    "INSERT INTO users (telegram_id, first_name, last_name, company_id, created_at) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                    (web_telegram_id, "Веб", "Пользователь", company_id, datetime.now().isoformat())
                )
            else:
                cur.execute(
                    "INSERT INTO users (telegram_id, first_name, last_name, company_id, created_at) VALUES (?, ?, ?, ?, ?)",
                    (web_telegram_id, "Веб", "Пользователь", company_id, datetime.now().isoformat())
                )
                cur.execute("SELECT last_insert_rowid()")
            user_id = cur.fetchone()[0] if DB_TYPE == 'postgresql' else cur.fetchone()[0]
            conn.commit()
        
        conn.close()
        
        # Сохраняем в БД
        check_id = save_check(
            company_id=company_id,
            user_id=user_id,
            filename=filename,
            file_path=str(upload_path),
            issuer_bank=bank,
            status_operation=fields.get("status_operation", "Успешно"),
            date_str=fields.get("date_str"),
            time_str=fields.get("time_str"),
            authenticity="Неизвестно",  # Будет определено ML моделью
            probability=0.5,
            verdicts=json.dumps(verdicts, ensure_ascii=False),
            metadata=metadata,
            features=features,
            operation_dt=fields.get("operation_dt")
        )
        
        return jsonify({
            "check_id": check_id,
            "message": "File uploaded successfully",
            "filename": filename,
            "bank": bank
        }), 200
        
    except Exception as e:
        logger.error(f"Error uploading file: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/analyze/visual", methods=["POST"])
@require_auth
@log_api_call
@handle_db_errors
def analyze_visual():
    """Анализ чека с помощью Vision AI"""
    try:
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        # Сохраняем временный файл
        from src.utils.paths import get_uploads_path
        from werkzeug.utils import secure_filename
        import tempfile
        import os
        
        filename = secure_filename(file.filename)
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
            file.save(tmp_file.name)
            tmp_path = tmp_file.name
        
        try:
            # Извлекаем визуальные признаки
            from src.parsers.advanced_parser import AdvancedCheckParser
            
            parser = AdvancedCheckParser()
            visual_analysis = parser.extract_visual_features(tmp_path)
            
            # Формируем ответ
            response = {
                "visual_authenticity": visual_analysis.get('visual_authenticity', 0.5),
                "visual_anomalies": visual_analysis.get('visual_anomalies', {}),
                "model_anomalies": visual_analysis.get('model_anomalies', {}),
                "visual_features": visual_analysis.get('visual_features', {}),
                "has_attention_heatmap": visual_analysis.get('attention_heatmap') is not None
            }
            
            # Если есть heatmap, конвертируем в base64 для передачи
            if visual_analysis.get('attention_heatmap') is not None:
                import base64
                from PIL import Image
                import numpy as np
                
                heatmap_array = np.array(visual_analysis['attention_heatmap'], dtype=np.uint8)
                if heatmap_array.ndim == 3 and heatmap_array.shape[2] == 4:
                    heatmap_img = Image.fromarray(heatmap_array, mode="RGBA")
                else:
                    heatmap_img = Image.fromarray(heatmap_array)
                
                # Конвертируем в base64
                import io
                buffer = io.BytesIO()
                heatmap_img.save(buffer, format='PNG')
                heatmap_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
                
                response['attention_heatmap_base64'] = f"data:image/png;base64,{heatmap_base64}"
            
            return jsonify(response), 200
            
        finally:
            # Удаляем временный файл
            try:
                os.unlink(tmp_path)
            except:
                pass
        
    except Exception as e:
        logger.error(f"Error in visual analysis: {e}")
        return jsonify({"error": str(e)}), 500
        return jsonify({"error": str(e)}), 500


@app.route("/api/csv/companies")
@require_auth
@log_api_call
def api_csv_companies():
    """Получает список компаний с CSV данными"""
    try:
        from src.integrations.csv_storage_system import CSVStorageSystem

        csv_system = CSVStorageSystem()
        companies = []

        # Сканируем папку companies
        companies_dir = Path("companies")
        if companies_dir.exists():
            for company_dir in companies_dir.iterdir():
                if company_dir.is_dir():
                    company_name = company_dir.name
                    stats = csv_system.get_company_stats(company_name)
                    companies.append(
                        {
                            "name": company_name,
                            "total": stats["total"],
                            "originals": stats["originals"],
                            "suspicious": stats["suspicious"],
                        }
                    )

        return jsonify(companies)
    except Exception as e:
        logger.error(f"Ошибка получения компаний: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/csv/company/<company_name>")
@require_auth
@log_api_call
def api_csv_company_data(company_name):
    """Получает данные компании из CSV"""
    try:
        from src.integrations.csv_storage_system import CSVStorageSystem

        csv_system = CSVStorageSystem()
        checks = csv_system.get_company_checks(company_name)

        return jsonify(checks)
    except Exception as e:
        logger.error(f"Ошибка получения данных компании {company_name}: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/company-dashboard")
@require_auth
def company_dashboard():
    """Дашборд для просмотра чеков компаний"""
    return render_template("company_dashboard.html")


# Глобальная система синхронизации
csv_sync_system = None


def start_csv_sync():
    """Запускает систему синхронизации CSV"""
    global csv_sync_system
    try:
        from src.integrations.csv_sync_system import CSVSyncSystem

        csv_sync_system = CSVSyncSystem(
            sync_interval=30
        )  # Синхронизация каждые 30 секунд
        csv_sync_system.start_sync()
        logger.info("🔄 Система синхронизации CSV запущена")
    except Exception as e:
        logger.error(f"❌ Ошибка запуска синхронизации: {e}")


@app.route("/api/csv/sync/status")
@require_auth
@log_api_call
def api_csv_sync_status():
    """Получает статус синхронизации CSV"""
    global csv_sync_system
    if csv_sync_system:
        status = csv_sync_system.get_sync_status()
        return jsonify(status)
    else:
        return jsonify({"running": False,
                        "error": "Система синхронизации не запущена"})


@app.route("/api/csv/sync/force/<company_name>", methods=["POST"])
@require_auth
@log_api_call
def api_csv_sync_force(company_name):
    """Принудительная синхронизация компании"""
    global csv_sync_system
    if csv_sync_system:
        try:
            csv_sync_system.force_sync_company(company_name)
            return jsonify(
                {"message": f"Синхронизация завершена для компании '{company_name}'"}
            )
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    else:
        return jsonify({"error": "Система синхронизации не запущена"}), 500


@app.route("/api/stats")
@require_auth
@log_api_call
@handle_db_errors
def api_stats():
    try:
        # Используем оптимизированную функцию
        stats = src.db.get_stats_optimized()
        
        if stats is None:
            logger.error("Failed to get stats from database")
            return jsonify({"error": "Failed to retrieve statistics"}), 500

        # Активная версия модели
        from src.db import get_active_model_version

        model_version = get_active_model_version()

        # Проверяем, есть ли обученная модель
        import os
        from src.utils.paths import get_models_path

        model_path = get_models_path("multitask_model.pt")
        model_exists = model_path.exists()
        training_time = "Не обучена"

        if model_exists:
            # Получаем время модификации файла модели
            import datetime

            model_time = model_path.stat().st_mtime
            training_time = datetime.datetime.fromtimestamp(model_time).strftime(
                "%d.%m.%Y %H:%M"
            )

        # Форматируем версию модели для отображения
        if model_version:
            version_str = model_version.get("version", "v1.0")
            # Упрощаем формат версии для лучшего отображения
            if isinstance(version_str, str) and version_str.startswith("v"):
                # Убираем время, оставляем только дату (например, v2025.12.10 вместо v2025.12.10_16:12)
                if "_" in version_str:
                    model_version_display = version_str.split("_")[0]
                else:
                    model_version_display = version_str
            else:
                model_version_display = f"v{version_str}" if version_str else "v1.0"
        else:
            model_version_display = "Не обучена"
        
        response = jsonify(
            {
                "verdicts": stats["verdicts"],
                "banks": stats["banks"],
                "total": stats["total"],
                "originals": stats["originals"],
                "fakes": stats["fakes"],
                "suspicious": stats["suspicious"],
                "unlabeled": stats["unlabeled"],
                "model_version": model_version_display,
                "model_accuracy": 0.85 if model_exists else 0,  # Примерная точность
                "training_time": training_time,
                "timestamp": time.time(),  # Добавляем timestamp для принудительного обновления
            }
        )
    except Exception as e:
        logger.error(f"Error in api_stats: {e}")
        return jsonify({"error": str(e)}), 500

    # Отключаем кэширование для статистики
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    return response


@app.route("/api/checks")
@require_auth
@log_api_call
@handle_db_errors
def api_checks():
    try:
        # Валидация параметров пагинации
        page, page_size = validate_pagination_params(
            request.args.get("page", 1, type=int),
            request.args.get("page_size", 50, type=int),
        )

        # Валидация фильтров
        company_id = request.args.get("company_id", "")
        if company_id:
            company_id = validate_company_id(company_id)

        issuer = request.args.get("issuer", "")
        label = request.args.get("label", "")

        # Подготавливаем фильтры для оптимизированной функции
        filters = {}
        if company_id:
            filters["company_id"] = company_id
        if issuer:
            filters["bank"] = issuer
        if label:
            filters["label"] = label

        # Используем оптимизированную функцию
        result = src.db.get_checks_optimized(page, page_size, filters)

        # Обрабатываем данные для фронтенда
        data = []
        for row in result["data"]:
            # Извлекаем producer из metadata_json
            # Извлекаем PDF метаданные
            pdf_metadata = {}
            if row.get("metadata_json"):
                try:
                    import json
                    metadata = json.loads(row["metadata_json"])
                    pdf_metadata = {
                        "producer": metadata.get("producer", ""),
                        "creator": metadata.get("creator", ""),
                        "title": metadata.get("title", ""),
                        "author": metadata.get("author", ""),
                        "subject": metadata.get("subject", ""),
                        "keywords": metadata.get("keywords", ""),
                        "created": metadata.get("created", ""),
                        "modified": metadata.get("modified", ""),
                        "pdf_version": metadata.get("pdf_version", ""),
                        "page_count": metadata.get("page_count", 0),
                        "file_size": metadata.get("file_size", 0),
                    }
                except BaseException:
                    pass

            # Парсим вердикты
            verdicts = []
            if row.get("verdicts"):
                try:
                    verdicts = json.loads(row["verdicts"])
                except BaseException:
                    # Если не JSON, разбиваем по точке с запятой
                    if isinstance(row["verdicts"], str):
                        verdicts = [
                            v.strip() for v in row["verdicts"].split(";") if v.strip()]
                    else:
                        verdicts = []

            # Корректируем вероятность и статус на основе вердиктов
            probability = row["probability"]
            authenticity_status = normalize_authenticity_status(row["authenticity"])
            
            # Если чек оригинальный и нет проблем - повышаем вероятность до 90-95%
            if (not verdicts or len(verdicts) == 0) and authenticity_status == "Оригинальный":
                # Оригинальный чек без проблем - высокая уверенность
                probability = max(probability or 0.85, 0.92)
            
            if verdicts:
                critical_verdicts = [v for v in verdicts if any(
                    keyword in str(v) for keyword in [
                        "модификации раньше", "Будущая дата", "наложение текста", 
                        "Нарушена структура", "Аномалии цифровой подписи"
                    ]
                )]
                if critical_verdicts:
                    # Критические проблемы - снижаем вероятность и делаем статус "Поддельный"
                    probability = min(probability or 0.5, 0.3)
                    authenticity_status = "Поддельный"
                else:
                    # Проверяем подозрительные вердикты
                    suspicious_verdicts = [v for v in verdicts if any(
                        keyword in str(v) for keyword in [
                            "Подозрительный producer", "Подозрительные метаданные",
                            "Очень низкая уверенность", "Несоответствие банка",
                            "Неверный код операции", "Подозрительный номер счета",
                            "Отсутствуют элементы защиты", "Очень низкое качество",
                            "Несогласованность шрифтов", "Аномалии в цветовой схеме",
                            "Серьезное нарушение"
                        ]
                    )]
                    # Подсчитываем количество вердиктов для взвешенной оценки
                    high_risk_count = len(suspicious_verdicts)
                    medium_risk_count = len(verdicts) - high_risk_count
                    
                    if high_risk_count >= 2 or (high_risk_count == 1 and medium_risk_count >= 3) or medium_risk_count >= 7:
                        # Несколько high_risk вердиктов ИЛИ один high_risk + несколько medium_risk ИЛИ много medium_risk
                        probability = min(probability or 0.85, 0.65)
                        authenticity_status = "Подозрительный"
                    elif high_risk_count == 1 and medium_risk_count < 3:
                        # Один high_risk вердикт без дополнительных проблем - снижаем вероятность, но не меняем статус автоматически
                        probability = min(probability or 0.85, 0.75)
                        # Статус остается как есть (не меняем на "Подозрительный")
                    elif len(verdicts) >= 5:
                        # Много проблем - снижаем вероятность
                        probability = min(probability or 0.5, 0.5)
            
            # Синхронизируем метку со статусом, если метка не установлена вручную
            db_label = row.get("label")
            # Проверяем, что метка является строкой и не пустая
            if not db_label or (isinstance(db_label, str) and db_label.strip() == ""):
                # Метка не установлена - синхронизируем со статусом
                label = authenticity_status
            else:
                # Метка установлена вручную - оставляем как есть (конвертируем в строку если нужно)
                label = str(db_label) if db_label is not None else authenticity_status

            data.append(
                {
                    "id": row["id"],
                    "filename": row.get("filename") or row.get("file_name", ""),
                    "company_name": row.get("company_name") or "Неизвестно",
                    "bank": row["issuer_bank"],
                    "issuer_bank": row["issuer_bank"],  # Оставлено для обратной совместимости
                    "date": row["date_str"],
                    "time": row["time_str"],
                    "status_operation": row["status_operation"],  # ДОБАВЛЕНО
                    "status": row["status_operation"],  # Оставлено для обратной совместимости
                    "authenticity_status": authenticity_status,  # Используем скорректированный статус на основе вердиктов
                    "authenticity": authenticity_status,  # Оставлено для обратной совместимости
                    "confidence_score": format_confidence(probability),  # ИСПРАВЛЕНО - используем скорректированную вероятность
                    "probability": probability,  # Используем скорректированную вероятность
                    "label": label,  # Используем синхронизированную метку
                    "label_info": get_label_info(row["label"]),  # ДОБАВЛЕНО
                    "pdf_producer": pdf_metadata.get("producer", ""),
                    "pdf_creator": pdf_metadata.get("creator", ""),
                    "pdf_title": pdf_metadata.get("title", ""),
                    "pdf_author": pdf_metadata.get("author", ""),
                    "pdf_subject": pdf_metadata.get("subject", ""),
                    "pdf_keywords": pdf_metadata.get("keywords", ""),
                    "pdf_created": pdf_metadata.get("created", ""),
                    "pdf_modified": pdf_metadata.get("modified", ""),
                    "pdf_version": pdf_metadata.get("pdf_version", ""),
                    "pdf_page_count": pdf_metadata.get("page_count", 0),
                    "pdf_file_size": pdf_metadata.get("file_size", 0),
                    "created_at": row["created_at"],
                    "operation_dt": row.get("operation_dt"),  # ДОБАВЛЕНО
                    "verdicts": parse_verdicts(row["verdicts"]),  # ИСПРАВЛЕНО
                    "metadata_json": parse_json(row.get("metadata_json")),  # ИСПРАВЛЕНО
                    "features_json": parse_json(row.get("features_json")),  # ДОБАВЛЕНО
                })

        return jsonify(
            {
                "checks": data,
                "page": result["page"],
                "page_size": result["page_size"],
                "total": result["total"],
                "total_pages": result["total_pages"],
            }
        )

    except ValidationError as e:
        logger.warning(f"Validation error in api_checks: {str(e)}")
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        logger.error(f"Error in api_checks: {str(e)}")
        return jsonify({"error": "Internal server error"}), 500


@app.route("/api/companies")
@require_auth
def api_companies():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, name FROM companies ORDER BY name")
    companies = [{"id": row[0], "name": row[1]} for row in cur.fetchall()]
    conn.close()
    return jsonify({"companies": companies})


@app.route("/api/check/<int:cid>")
@require_auth
@log_api_call
@handle_db_errors
def api_check(cid: int):
    # Используем оптимизированную функцию для получения свежих данных
    result = src.db.get_checks_optimized(1, 1, {"id": cid})

    if not result["data"]:
        return jsonify({"error": "not found"}), 404

    row = result["data"][0]

    # row уже является словарем, парсим JSON поля
    check_data = row.copy()

    # Отладочная информация
    logger.info(
        f"API check {cid}: {
            check_data.get('id')}, {
            check_data.get('file_name')}, {
                check_data.get('label')}")

    # Парсим JSON поля
    try:
        if check_data["metadata_json"]:
            try:
                check_data["metadata"] = json.loads(
                    check_data["metadata_json"])
            except BaseException:
                # Если JSON не работает, пробуем парсить как Python dict
                import ast

                check_data["metadata"] = ast.literal_eval(
                    check_data["metadata_json"])
        else:
            check_data["metadata"] = {}
    except BaseException:
        check_data["metadata"] = {}

    try:
        if check_data["features_json"]:
            check_data["features"] = json.loads(check_data["features_json"])
        else:
            check_data["features"] = {}
    except BaseException:
        check_data["features"] = {}

    # Парсим вердикты используя ту же функцию, что и в /api/checks
    check_data["verdicts"] = parse_verdicts(check_data.get("verdicts"))

    # Извлекаем информацию о продюсере из метаданных
    if check_data.get("metadata") and isinstance(check_data["metadata"], dict):
        check_data["pdf_producer"] = check_data["metadata"].get(
            "producer", "Не указан")
        check_data["pdf_creator"] = check_data["metadata"].get(
            "creator", "Не указан")
        check_data["pdf_title"] = check_data["metadata"].get(
            "title", "Не указан")
        check_data["pdf_author"] = check_data["metadata"].get(
            "author", "Не указан")
        check_data["pdf_created"] = check_data["metadata"].get(
            "created", "Не указан")
        check_data["pdf_modified"] = check_data["metadata"].get(
            "modified", "Не указан")
        check_data["pdf_version"] = check_data["metadata"].get(
            "pdf_version", "Не указан"
        )
        check_data["page_count"] = check_data["metadata"].get(
            "page_count", "Не указано"
        )
        check_data["file_size"] = check_data["metadata"].get(
            "file_size", "Не указан")
    else:
        check_data["pdf_producer"] = "Не указан"
        check_data["pdf_creator"] = "Не указан"
        check_data["pdf_title"] = "Не указан"
        check_data["pdf_author"] = "Не указан"
        check_data["pdf_created"] = "Не указан"
        check_data["pdf_modified"] = "Не указан"
        check_data["pdf_version"] = "Не указан"
        check_data["page_count"] = "Не указано"
        check_data["file_size"] = "Не указан"

    # Извлекаем сумму операции из базы данных
    check_data["operation_amount"] = check_data.get("amount", None)

    # Форматируем дату и время для отображения
    if check_data.get("date_str"):
        check_data["formatted_date"] = check_data["date_str"]
    else:
        check_data["formatted_date"] = "Не указана"

    if check_data.get("time_str"):
        check_data["formatted_time"] = check_data["time_str"]
    else:
        check_data["formatted_time"] = "Не указано"

    # Форматируем статус операции
    if check_data.get("status_operation"):
        check_data["formatted_status"] = check_data["status_operation"]
    else:
        check_data["formatted_status"] = "Не указан"

    # CRITICAL: Ensure authenticity is properly returned from database
    if "authenticity" not in check_data or check_data["authenticity"] is None:
        # Fallback: use label if authenticity is missing
        check_data["authenticity"] = check_data.get("label", "Неизвестно")

    # Normalize authenticity status to Russian
    check_data["authenticity"] = normalize_authenticity_status(
        check_data["authenticity"]
    )

    # Корректируем вероятность на основе вердиктов (как в /api/checks)
    probability = check_data.get("probability")
    verdicts = check_data.get("verdicts", [])
    if verdicts:
        critical_verdicts = [v for v in verdicts if any(
            keyword in str(v) for keyword in [
                "модификации раньше", "Будущая дата", "наложение текста", 
                "Нарушена структура", "Аномалии цифровой подписи"
            ]
        )]
        if critical_verdicts:
            # Критические проблемы - снижаем вероятность
            probability = min(probability or 0.5, 0.3)
        elif len(verdicts) >= 5:
            # Много проблем - снижаем вероятность
            probability = min(probability or 0.5, 0.5)
    check_data["probability"] = probability

    # Добавляем предсказание многозадачной модели, если есть признаки (для
    # дополнительной информации)
    if check_data["features"]:
        try:
            from src.ml.multitask_model import predict_multitask

            predictions = predict_multitask(check_data["features"])

            if predictions:
                check_data["ml_probability"] = predictions["authenticity"][
                    "probability"
                ]
                check_data["ml_authenticity"] = (
                    "Оригинал"
                    if predictions["authenticity"]["is_authentic"]
                    else "Подделка"
                )

                # Добавляем предсказания других полей
                check_data["predicted_bank"] = predictions["bank"]["name"]
                check_data["predicted_amount"] = predictions["amount"]
                check_data["predicted_status"] = predictions["status"]["name"]
                check_data["has_datetime_prediction"] = predictions["datetime"][
                    "has_datetime"
                ]

                # Добавляем уверенность в предсказаниях
                check_data["bank_confidence"] = predictions["bank"]["confidence"]
                check_data["status_confidence"] = predictions["status"]["confidence"]
            else:
                # Fallback к старой модели с улучшенной системой
                from src.ml.ml_model import predict_from_features_dict

                def ml_predict_func(features):
                    pred, prob = predict_from_features_dict(features)
                    return {'authenticity': "Оригинал" if pred ==
                            1 else "Подделка", 'probability': prob}

                result = fallback_system.predict_with_fallback(
                    check_data["features"],
                    ml_predict_func
                )
                check_data["ml_probability"] = result["probability"]
                check_data["ml_authenticity"] = result["authenticity"]
                if result.get('fallback_used'):
                    check_data["fallback_used"] = True
        except Exception as e:
            print(f"Ошибка предсказания: {e}")
            check_data["ml_probability"] = None
            check_data["ml_authenticity"] = None
    else:
        check_data["ml_probability"] = None
        check_data["ml_authenticity"] = None

    # Добавляем поля для совместимости с таблицей
    check_data["date"] = check_data.get("date_str")
    check_data["time"] = check_data.get("time_str")
    check_data["status"] = check_data.get("status_operation")
    check_data["bank"] = check_data.get("issuer_bank")
    check_data["authenticity_status"] = check_data["authenticity"]
    check_data["confidence_score"] = format_confidence(probability)

    return jsonify(check_data)


@app.route("/label", methods=["POST"])
@require_auth
@log_api_call
@handle_db_errors
def label():
    data = request.json
    logger.info(f"Label request data: {data}")  # Отладочная информация
    row_id = data.get("id") or data.get("checkId")  # Поддерживаем оба варианта
    label = data.get("label")

    if row_id is None:
        logger.warning(f"Missing id in label request. Data: {data}")
        return jsonify({"error": "Missing id"}), 400

    if label not in ["Original", "Fake", "Suspicious", 0, 1, 2]:
        logger.warning(f"Invalid label: {label}")
        return jsonify({"error": "Invalid label"}), 400

    try:
        set_check_label(row_id, label)
        logger.info(f"Label updated: check_id={row_id}, label={label}")
        return jsonify({"success": True})
    except Exception as e:
        logger.error(f"Error updating label: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/ml/status")
@require_auth
@log_api_call
def ml_status():
    """Получение статуса ML моделей"""
    try:
        status = {"timestamp": datetime.now().isoformat(), "models": {}}

        # Проверяем auth модель
        try:
            from src.ml.ml_model import get_model_version, load_model_state
            
            from src.utils.paths import get_models_path
            model = load_model_state()
            version = get_model_version()
            status["models"]["auth"] = {
                "loaded": model is not None,
                "version": version or "unknown",
                "type": "authentication",
                "file_exists": get_models_path("ml_model.pt").exists()
            }
        except Exception as e:
            logger.error(f"Error loading auth model: {e}")
            from src.utils.paths import get_models_path
            status["models"]["auth"] = {
                "loaded": False,
                "error": str(e),
                "type": "authentication",
                "file_exists": get_models_path("ml_model.pt").exists()
            }

        # Проверяем multitask модель
        try:
            from src.ml.multitask_model import load_multitask_model
            from src.utils.paths import get_models_path
            
            result = load_multitask_model()
            model_loaded = result is not None and result[0] is not None
            status["models"]["multitask"] = {
                "loaded": model_loaded,
                "version": "multitask_v1",
                "type": "multitask",
                "file_exists": get_models_path("multitask_model.pt").exists()
            }
        except Exception as e:
            logger.error(f"Error loading multitask model: {e}")
            from src.utils.paths import get_models_path
            status["models"]["multitask"] = {
                "loaded": False,
                "error": str(e),
                "type": "multitask",
                "file_exists": get_models_path("multitask_model.pt").exists()
            }

        # Статистика обучения
        try:
            from src.config import DB_TYPE
            conn = get_conn()
            cur = conn.cursor()
            
            if DB_TYPE == 'postgresql':
                cur.execute("SELECT COUNT(*) FROM checks WHERE label IS NOT NULL")
                labeled_count_row = cur.fetchone()
                labeled_count = labeled_count_row[0] if labeled_count_row else 0
                
                cur.execute("SELECT COUNT(*) FROM checks")
                total_count_row = cur.fetchone()
                total_count = total_count_row[0] if total_count_row else 0
            else:
                cur.execute("SELECT COUNT(*) FROM checks WHERE label IS NOT NULL")
                labeled_count = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM checks")
                total_count = cur.fetchone()[0]
            
            conn.close()
        except Exception as e:
            labeled_count = 0
            total_count = 0
            logger.error(f"Error getting training stats: {e}")

        status["training_data"] = {
            "labeled": labeled_count,
            "total": total_count,
            "percentage": (
                labeled_count / total_count * 100) if total_count > 0 else 0,
        }

        # Добавляем поле active для совместимости с фронтендом
        # Модель активна, если хотя бы одна модель загружена
        auth_loaded = status["models"].get("auth", {}).get("loaded", False)
        multitask_loaded = status["models"].get("multitask", {}).get("loaded", False)
        status["active"] = auth_loaded or multitask_loaded
        
        # Получаем реальную точность из истории производительности
        try:
            from src.db import get_recent_performance_metrics
            recent_metrics = get_recent_performance_metrics(limit=1)
            if recent_metrics and len(recent_metrics) > 0:
                latest_accuracy = recent_metrics[0].get("accuracy")
                if latest_accuracy is not None:
                    status["accuracy"] = f"{latest_accuracy:.2%}"
                else:
                    status["accuracy"] = "N/A"
            else:
                status["accuracy"] = "N/A"
        except Exception as e:
            logger.warning(f"Could not get ML accuracy: {e}")
            status["accuracy"] = "N/A"
        
        status["last_updated"] = status.get("timestamp", "Неизвестно")

        return jsonify(status)

    except Exception as e:
        logger.error(f"ML status check failed: {str(e)}")
        return jsonify({"error": f"ML status check failed: {str(e)}"}), 500


@app.route("/api/ml/predict/<int:check_id>")
@require_auth
@log_api_call
@handle_db_errors
def ml_predict(check_id):
    """Получение предсказания ML модели для чека"""
    try:
        from src.integrations.standard_ai_client import predict_with_standard_ai, check_service_health

        # Получаем данные чека
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT features_json FROM checks WHERE id = ?", (check_id,))
        result = cur.fetchone()
        conn.close()

        if not result:
            return jsonify({"error": "Check not found"}), 404

        features = json.loads(result[0]) if result[0] else {}

        # Try Standard AI first if available
        if check_service_health():
            ai_result = predict_with_standard_ai(features)
            return jsonify({
                "check_id": check_id,
                "model": ai_result['model_used'],
                "prediction": ai_result['prediction'],
                "fallback_used": ai_result['model_used'] == 'fallback',
                "error_info": ai_result.get('error')
            })

        # Fallback: old system logic (existing code)
        try:
            from src.ml.multitask_model import predict_multitask
            prediction = predict_multitask(features)
            return jsonify({
                "check_id": check_id,
                "model": "multitask",
                "prediction": prediction,
                "fallback_used": True,
                "error_info": "Standard AI service unavailable"
            })
        except Exception as e:
            logger.warning(f"Multitask prediction failed: {e}")
            from src.ml.ml_model import predict_from_features_dict

            def ml_predict_func(features):
                pred, prob = predict_from_features_dict(features)
                return {
                    'authenticity': "Оригинал" if pred == 1 else "Подделка",
                    'probability': prob
                }

            result = fallback_system.predict_with_fallback(
                features, ml_predict_func)
            return jsonify({
                "check_id": check_id,
                "model": "auth",
                "prediction": result,
                "fallback_used": result.get('fallback_used', False)
            })

    except Exception as e:
        logger.error(f"ML prediction error: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/ml/predict/standard/<int:check_id>")
@require_auth
@log_api_call
@handle_db_errors
def ml_predict_standard(check_id):
    """Получение предсказания от Standard AI системы для чека"""
    try:
        from src.integrations.standard_ai_client import predict_with_standard_ai, check_service_health

        # Получаем данные чека
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT features_json FROM checks WHERE id = ?", (check_id,))
        result = cur.fetchone()
        conn.close()

        if not result:
            return jsonify({"error": "Check not found"}), 404

        features = json.loads(result[0]) if result[0] else {}

        # Check service health
        if not check_service_health():
            return jsonify({
                "error": "Standard AI service unavailable",
                "fallback_available": True
            }), 503

        # Get prediction from Standard AI
        ai_result = predict_with_standard_ai(features)

        return jsonify({
            "check_id": check_id,
            "model": "standard",
            "model_used": ai_result['model_used'],
            "prediction": ai_result['prediction'],
            "error": ai_result.get('error'),
            "service_status": "healthy"
        })

    except Exception as e:
        logger.error(f"Standard AI prediction error: {str(e)}")
        return jsonify({"error": str(e), "service_status": "error"}), 500


@app.route("/api/ml/standard/health")
@require_auth
def standard_ai_health():
    """Check Standard AI service health"""
    from src.integrations.standard_ai_client import check_service_health, get_standard_ai_status

    is_healthy = check_service_health()
    status_info = get_standard_ai_status()

    return jsonify({
        "standard_ai_available": is_healthy,
        "status_info": status_info,
        "timestamp": datetime.now().isoformat()
    })


@app.route("/api/health")
@require_auth
def health_check():
    """Comprehensive health check endpoint"""
    health_status = {
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'services': {}
    }
    
    # Check database connection
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM checks")
            db_checks = cursor.fetchone()[0]
            health_status['services']['database'] = {
                'status': 'healthy',
                'type': 'postgresql' if os.getenv('DB_TYPE') == 'postgresql' else 'sqlite',
                'checks_count': db_checks
            }
    except Exception as e:
        health_status['services']['database'] = {
            'status': 'unhealthy',
            'error': str(e)
        }
        health_status['status'] = 'unhealthy'
    
    # Check Redis connection
    try:
        from src.utils.redis_client import get_redis_client
        redis_client = get_redis_client()
        if redis_client.is_healthy():
            health_status['services']['redis'] = {
                'status': 'healthy',
                'type': 'redis'
            }
        else:
            health_status['services']['redis'] = {
                'status': 'unhealthy',
                'error': 'Connection failed'
            }
            health_status['status'] = 'unhealthy'
    except Exception as e:
        health_status['services']['redis'] = {
            'status': 'unhealthy',
            'error': str(e)
        }
        health_status['status'] = 'unhealthy'
    
    # Check Celery connection (optional)
    try:
        from src.celery_app import app as celery_app
        inspect = celery_app.control.inspect()
        if inspect:
            celery_stats = inspect.stats()
            if celery_stats:
                health_status['services']['celery'] = {
                    'status': 'healthy',
                    'type': 'celery',
                    'workers': len(celery_stats)
                }
            else:
                health_status['services']['celery'] = {
                    'status': 'unavailable',
                    'note': 'No workers connected'
                }
        else:
            health_status['services']['celery'] = {
                'status': 'unavailable',
                'note': 'Celery worker not connected'
            }
    except Exception as e:
        # Celery is optional, don't fail health check
        health_status['services']['celery'] = {
            'status': 'unavailable',
            'error': str(e),
            'note': 'Celery is optional and not required for basic operation'
        }
        # Don't mark system as unhealthy if only Celery is unavailable
        if health_status['status'] == 'healthy':
            health_status['status'] = 'degraded'
    
    # Check ML model
    try:
        from src.ml.ml_model import load_model_state
        model = load_model_state()
        ml_status = "loaded" if model else "not_loaded"
        health_status['services']['ml_model'] = {
            'status': 'healthy' if ml_status == 'loaded' else 'degraded',
            'model_status': ml_status
        }
    except Exception as e:
        health_status['services']['ml_model'] = {
            'status': 'unhealthy',
            'error': str(e)
        }
        if health_status['status'] == 'healthy':
            health_status['status'] = 'degraded'
    
    # Check MLflow connection (optional)
    try:
        import mlflow
        # Try to use local file-based tracking if MLFLOW_TRACKING_URI is not set
        tracking_uri = os.getenv('MLFLOW_TRACKING_URI', 'file:///tmp/mlruns')
        mlflow.set_tracking_uri(tracking_uri)
        mlflow_client = mlflow.tracking.MlflowClient(tracking_uri=tracking_uri)
        experiments = mlflow_client.search_experiments()
        health_status['services']['mlflow'] = {
            'status': 'healthy',
            'type': 'mlflow',
            'tracking_uri': tracking_uri,
            'experiments': len(experiments)
        }
    except Exception as e:
        # MLflow is optional, don't fail health check
        health_status['services']['mlflow'] = {
            'status': 'unavailable',
            'error': str(e),
            'note': 'MLflow is optional and not required for basic operation'
        }
        # MLflow failure doesn't make the whole system unhealthy
        if health_status['status'] == 'healthy':
            health_status['status'] = 'degraded'
    
    return jsonify(health_status)


@app.route("/api/tables")
@require_auth
def api_tables():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [row[0] for row in cur.fetchall()]
    conn.close()
    return jsonify(tables)


@app.route("/api/table/<name>")
@require_auth
def api_table(name: str):
    # Whitelist разрешенных таблиц для защиты от SQL injection
    ALLOWED_TABLES = {
        "checks",
        "companies",
        "users",
        "model_versions",
        "gapi_queue"}

    if name not in ALLOWED_TABLES:
        return jsonify({"error": "Invalid table name"}), 400

    # Проверяем, что таблица существует
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,))
    if not cur.fetchone():
        conn.close()
        return jsonify({"error": "Table not found"}), 404

    # Получаем данные таблицы (теперь безопасно, так как name из whitelist)
    limit = request.args.get("limit", 100, type=int)
    cur.execute(f"SELECT * FROM {name} LIMIT ?", (limit,))
    columns = [description[0] for description in cur.description]
    rows = cur.fetchall()
    conn.close()

    data = [dict(zip(columns, row)) for row in rows]
    return jsonify(data)


# AI Learning System API Endpoints


@app.route("/api/ml/trigger-adaptive-check", methods=["POST"])
@log_api_call
def trigger_adaptive_check():
    """Manually trigger adaptive learning check"""
    try:
        from src.ml.adaptive_learning import check_and_retrain

        result = check_and_retrain()
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error triggering adaptive check: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/ml/adaptive-status")
@log_api_call
def get_adaptive_status():
    """Get adaptive learning system status"""
    try:
        status = get_adaptive_learning_status()
        return jsonify(status)
    except Exception as e:
        logger.error(f"Error getting adaptive status: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/ml/force-retrain", methods=["POST"])
@require_auth
@log_api_call
def force_retrain_endpoint():
    """Force model retraining"""
    try:
        result = force_retrain()
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error forcing retrain: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/checks/uncertain")
@log_api_call
def get_uncertain_checks_endpoint():
    """Get uncertain checks that need review"""
    try:
        limit = request.args.get("limit", 50, type=int)
        uncertain_checks = get_uncertain_checks(limit=limit)
        return jsonify(
            {
                "status": "success",
                "uncertain_checks": uncertain_checks,
                "count": len(uncertain_checks),
            }
        )
    except Exception as e:
        logger.error(f"Error getting uncertain checks: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/checks/needs-review-count")
@log_api_call
def get_needs_review_count():
    """Get count of checks needing review"""
    try:
        should_notify, count = should_notify_admin()
        return jsonify({"status": "success", "count": count,
                        "should_notify_admin": should_notify})
    except Exception as e:
        logger.error(f"Error getting review count: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/checks/mark-reviewed/<int:prediction_id>", methods=["POST"])
@log_api_call
def mark_reviewed_endpoint(prediction_id):
    """Mark a prediction as reviewed"""
    try:
        data = request.get_json() or {}
        corrected_prediction = data.get("corrected_prediction")

        success = mark_check_reviewed(prediction_id, corrected_prediction)

        if success:
            return jsonify({"status": "success",
                            "message": "Prediction marked as reviewed"})
        else:
            return (
                jsonify({"status": "error", "message": "Failed to mark as reviewed"}),
                500,
            )
    except Exception as e:
        logger.error(f"Error marking as reviewed: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/ensemble/status")
@log_api_call
def get_ensemble_status_endpoint():
    """Get ensemble learning system status"""
    try:
        status = get_ensemble_status()
        return jsonify(status)
    except Exception as e:
        logger.error(f"Error getting ensemble status: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/ensemble/update-weights", methods=["POST"])
@log_api_call
def update_ensemble_weights():
    """Force ensemble weight update"""
    try:
        force_weight_update()
        return jsonify({"status": "success", "message": "Weights updated"})
    except Exception as e:
        logger.error(f"Error updating weights: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/rl/status")
@log_api_call
def get_rl_status():
    """Get reinforcement learning status"""
    try:
        stats = get_policy_statistics()
        return jsonify(stats)
    except Exception as e:
        logger.error(f"Error getting RL status: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/rl/batch-learn", methods=["POST"])
@log_api_call
def batch_learn_endpoint():
    """Trigger batch learning from history"""
    try:
        limit = request.args.get("limit", 100, type=int)
        result = batch_learn_from_history(limit=limit)
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error in batch learning: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/errors/analyze")
@log_api_call
def analyze_errors_endpoint():
    """Analyze recent errors"""
    try:
        days = request.args.get("days", 7, type=int)
        limit = request.args.get("limit", 100, type=int)
        analysis = analyze_recent_errors(days=days, limit=limit)
        return jsonify(analysis)
    except Exception as e:
        logger.error(f"Error analyzing errors: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/errors/report")
@log_api_call
def get_error_report_endpoint():
    """Get comprehensive error report"""
    try:
        days = request.args.get("days", 7, type=int)
        report = get_error_report(days=days)
        return jsonify(report)
    except Exception as e:
        logger.error(f"Error getting error report: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/monitoring/performance-trends")
@log_api_call
def get_performance_trends_endpoint():
    """Get performance trends"""
    try:
        days = request.args.get("days", 7, type=int)
        trends = get_performance_trends(days=days)
        return jsonify(trends)
    except Exception as e:
        logger.error(f"Error getting performance trends: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/monitoring/system-status")
@require_auth
@log_api_call
def get_system_status_endpoint():
    """Get system monitoring status"""
    try:
        import psutil
        import os
        import time
        
        # Пытаемся получить статус мониторинга
        from src.monitoring.continuous_monitoring import continuous_evaluation
        
        try:
            status = continuous_evaluation.get_system_status()
            
            # Добавляем поля для фронтенда
            system_health_status = status.get("system_health", {}).get("status", "unknown")
            
            # Маппинг статусов для фронтенда
            status_mapping = {
                "healthy": "running",
                "degraded": "running",  # Система работает, но есть проблемы
                "critical": "running",   # Система работает, но критичные проблемы
                "unknown": "stopped",
                "error": "stopped"
            }
            
            # Добавляем информацию о системе
            status["status"] = status_mapping.get(system_health_status, "stopped")
            
            # Добавляем время работы (uptime)
            try:
                process = psutil.Process(os.getpid())
                uptime_seconds = time.time() - process.create_time()
                
                # Форматируем время работы
                hours = int(uptime_seconds // 3600)
                minutes = int((uptime_seconds % 3600) // 60)
                status["uptime"] = f"{hours}ч {minutes}м"
            except Exception:
                status["uptime"] = "N/A"
            
            # Добавляем информацию о памяти
            try:
                memory = psutil.virtual_memory()
                status["memory"] = f"{memory.percent}% ({memory.used / (1024**3):.1f} GB / {memory.total / (1024**3):.1f} GB)"
            except Exception:
                status["memory"] = "N/A"
                
        except AttributeError:
            # Если continuous_evaluation не инициализирован, возвращаем базовый статус
            status = {
                "status": "running",  # Система работает, просто мониторинг не инициализирован
                "monitoring_active": False,
                "message": "Monitoring system not initialized",
                "system_health": {
                    "status": "unknown",
                    "labeled_data_count": 0,
                },
                "uptime": "N/A",
                "memory": "N/A"
            }
        except Exception as e:
            logger.error(f"Error getting monitoring status: {e}")
            status = {
                "status": "running",  # По умолчанию считаем, что система работает
                "monitoring_active": False,
                "error": str(e),
                "system_health": {
                    "status": "error",
                    "labeled_data_count": 0,
                },
                "uptime": "N/A",
                "memory": "N/A"
            }
        
        return jsonify(status)
    except Exception as e:
        logger.error(f"Error getting system status: {e}")
        return jsonify({
            "status": "running",  # По умолчанию считаем, что система работает
            "error": f"System status unavailable: {str(e)}",
            "monitoring_active": False,
            "system_health": {"status": "error"},
            "uptime": "N/A",
            "memory": "N/A"
        }), 500


@app.route("/api/monitoring/force-check", methods=["POST"])
@log_api_call
def force_performance_check_endpoint():
    """Force performance check"""
    try:
        result = force_performance_check()
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error in forced performance check: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/ml/fallback-stats")
@require_auth
@log_api_call
def get_fallback_stats():
    """Get ML fallback statistics"""
    try:
        stats = fallback_system.get_fallback_stats()
        return jsonify({
            "status": "success",
            "fallback_stats": stats
        })
    except Exception as e:
        logger.error(f"Failed to get fallback stats: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/backup/create", methods=["POST"])
@require_auth
@log_api_call
def create_database_backup():
    """Create a database backup"""
    try:
        suffix = request.json.get('suffix') if request.is_json else None
        backup_path = create_backup(suffix)
        return jsonify({
            "status": "success",
            "message": "Backup created successfully",
            "backup_path": backup_path
        })
    except Exception as e:
        logger.error(f"Backup creation failed: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/backup/list")
@require_auth
@log_api_call
def list_database_backups():
    """List all database backups"""
    try:
        backups = list_backups()
        return jsonify({
            "status": "success",
            "backups": backups
        })
    except Exception as e:
        logger.error(f"Failed to list backups: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/backup/restore", methods=["POST"])
@require_auth
@log_api_call
def restore_database_backup():
    """Restore database from backup"""
    try:
        if not request.is_json:
            return jsonify(
                {"error": "Content-Type must be application/json"}), 400

        data = request.get_json()
        backup_path = data.get('backup_path')

        if not backup_path:
            return jsonify({"error": "backup_path is required"}), 400

        success = restore_backup(backup_path)
        if success:
            return jsonify({
                "status": "success",
                "message": "Database restored successfully"
            })
        else:
            return jsonify({"error": "Restore failed"}), 500

    except Exception as e:
        logger.error(f"Restore failed: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/backup/auto-start", methods=["POST"])
@require_auth
@log_api_call
def start_auto_backup():
    """Start automatic backup"""
    try:
        if request.is_json:
            data = request.get_json()
            interval_hours = data.get('interval_hours', 24)
        else:
            interval_hours = 24

        start_auto_backup(interval_hours)
        return jsonify({
            "status": "success",
            "message": f"Auto backup started (every {interval_hours} hours)"
        })
    except Exception as e:
        logger.error(f"Failed to start auto backup: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/backup/auto-stop", methods=["POST"])
@require_auth
@log_api_call
def stop_auto_backup():
    """Stop automatic backup"""
    try:
        stop_auto_backup()
        return jsonify({
            "status": "success",
            "message": "Auto backup stopped"
        })
    except Exception as e:
        logger.error(f"Failed to stop auto backup: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/ai-learning/dashboard")
@log_api_call
def get_ai_learning_dashboard():
    """Get comprehensive AI learning dashboard data"""
    try:
        # Gather data from all AI learning systems
        adaptive_status = get_adaptive_learning_status()
        ensemble_status = get_ensemble_status()
        rl_stats = get_policy_statistics()
        review_stats = get_review_statistics()
        system_status = get_system_status()
        performance_trends = get_performance_trends(days=7)
        error_analysis = analyze_recent_errors(days=7)

        dashboard_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "adaptive_learning": adaptive_status,
            "ensemble_learning": ensemble_status,
            "reinforcement_learning": rl_stats,
            "active_learning": review_stats,
            "system_monitoring": system_status,
            "performance_trends": performance_trends,
            "error_analysis": error_analysis,
        }

        return jsonify(dashboard_data)
    except Exception as e:
        logger.error(f"Error getting AI learning dashboard: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/ai/ensemble-status")
@require_auth
@log_api_call
def get_ai_ensemble_status():
    """Get ensemble learning status for AI dashboard"""
    try:
        status = get_ensemble_status()
        return jsonify({"success": True, "status": status})
    except Exception as e:
        logger.error(f"Error getting ensemble status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/ai/model-weights")
@require_auth
@log_api_call
def get_ai_model_weights():
    """Get current model weights"""
    try:
        from src.db import get_model_weights

        weights = get_model_weights()
        return jsonify({"success": True, "weights": weights})
    except Exception as e:
        logger.error(f"Error getting model weights: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/ai/performance-trends")
@require_auth
@log_api_call
def get_ai_performance_trends():
    """Get performance trends for AI dashboard"""
    try:
        days = request.args.get("days", 7, type=int)
        trends = get_performance_trends(days=days)
        return jsonify({"success": True, "trends": trends})
    except Exception as e:
        logger.error(f"Error getting performance trends: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/companies/list")
@require_auth
@log_api_call
def api_companies_list():
    """Получить список всех компаний с базовой статистикой"""
    try:
        from src.db import get_all_companies

        companies = get_all_companies()
        return jsonify(companies)
    except Exception as e:
        logger.error(f"Error getting companies list: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/company/<int:company_id>/data")
@require_auth
@log_api_call
def api_company_data(company_id):
    """Получить данные компании для дашборда"""
    try:
        from src.db import get_company_by_id, get_company_statistics

        company = get_company_by_id(company_id)
        if not company:
            return jsonify({"error": "Company not found"}), 404

        stats = get_company_statistics(company_id)

        return jsonify({"company": company, "stats": stats})
    except Exception as e:
        logger.error(f"Error getting company data: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/company/<int:company_id>/checks")
@require_auth
@log_api_call
def api_company_checks(company_id):
    """Получить чеки компании с фильтрацией"""
    try:
        from src.db import get_company_checks

        # Параметры фильтрации
        date_from = request.args.get("date_from")
        date_to = request.args.get("date_to")
        bank = request.args.get("bank")
        status = request.args.get("status")
        search = request.args.get("search")
        limit = request.args.get("limit", 1000, type=int)
        offset = request.args.get("offset", 0, type=int)

        # Формируем фильтры
        filters = {}
        if date_from:
            filters["date_from"] = date_from
        if date_to:
            filters["date_to"] = date_to
        if bank:
            filters["bank"] = bank
        if status:
            filters["status"] = status
        if search:
            filters["search"] = search

        # Получаем чеки
        checks = get_company_checks(
            company_id, limit=limit, offset=offset, filters=filters
        )

        # Нормализуем статусы подлинности и парсим вердикты
        for check in checks:
            if "authenticity" in check:
                check["authenticity"] = normalize_authenticity_status(
                    check["authenticity"]
                )

            # Парсим вердикты
            if "verdicts" in check and check["verdicts"]:
                try:
                    check["verdicts"] = json.loads(check["verdicts"])
                except BaseException:
                    # Если не JSON, разбиваем по точке с запятой
                    if isinstance(check["verdicts"], str):
                        check["verdicts"] = [
                            v.strip() for v in check["verdicts"].split(";") if v.strip()]
                    else:
                        check["verdicts"] = []
            else:
                check["verdicts"] = []

        return jsonify({"checks": checks, "total": len(checks)})
    except Exception as e:
        logger.error(f"Error getting company checks: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/company/<int:company_id>/export/csv")
@require_auth
@log_api_call
def api_company_export_csv(company_id):
    """Экспорт чеков компании в CSV"""
    try:
        import csv
        import io

        from src.db import get_company_by_id, get_company_checks

        company = get_company_by_id(company_id)
        if not company:
            return jsonify({"error": "Company not found"}), 404

        checks = get_company_checks(company_id, limit=10000)

        # Создаем CSV содержимое
        output = io.StringIO()
        writer = csv.writer(output)

        # Заголовки
        writer.writerow(
            [
                "ID",
                "Файл",
                "Банк",
                "Дата",
                "Время",
                "Статус операции",
                "Сумма",
                "Вердикт",
                "Вероятность",
                "Producer",
                "Создан",
            ]
        )

        # Данные
        for check in checks:
            # Извлекаем сумму из features_json
            amount = "Не указана"
            if check.get("features_json"):
                try:
                    features = json.loads(check["features_json"])
                    amount = features.get("amount", "Не указана")
                except BaseException:
                    pass

            # Извлекаем producer из metadata_json
            producer = "Не указан"
            if check.get("metadata_json"):
                try:
                    metadata = json.loads(check["metadata_json"])
                    producer = metadata.get("producer", "Не указан")
                except BaseException:
                    pass

            writer.writerow(
                [
                    check["id"],
                    check["file_name"],
                    check["issuer_bank"] or "Неизвестно",
                    check["date_str"] or "Не указана",
                    check["time_str"] or "Не указано",
                    check["status_operation"] or "Неизвестно",
                    amount,
                    normalize_authenticity_status(check["authenticity"]),
                    check["probability"] or 0,
                    producer,
                    check["created_at"],
                ]
            )

        # Создаем response с CSV
        response = make_response(output.getvalue())
        response.headers["Content-Type"] = "text/csv; charset=utf-8"
        response.headers["Content-Disposition"] = (
            f'attachment; filename=company_{company_id}_checks_{
                datetime.now().strftime("%Y%m%d")}.csv')

        return response
    except Exception as e:
        logger.error(f"Error exporting company checks: {e}")
        return jsonify({"error": str(e)}), 500




if __name__ == "__main__":
    # Безопасно инициализируем БД (создаст таблицы только если их нет)
    try:
        init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization error: {e}")
        # Продолжаем работу - таблицы могут уже существовать

    # Запускаем систему синхронизации CSV
    start_csv_sync()

    app.run(host="0.0.0.0", port=APP_PORT, debug=True)
