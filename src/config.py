# config.py
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()  # загружает .env, если есть

BASE_DIR = Path(__file__).parent.parent.resolve()

# =============================================================================
# DATA DIRECTORIES - создаются автоматически
# =============================================================================
# Определяем DATA_DIR первым
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Создаем подпапки
DATABASE_DIR = DATA_DIR / "database"
DATABASE_DIR.mkdir(parents=True, exist_ok=True)

BACKUPS_DIR = DATA_DIR / "backups"
BACKUPS_DIR.mkdir(parents=True, exist_ok=True)

# =============================================================================
# APPLICATION SETTINGS
# =============================================================================
APP_ENV = os.getenv("APP_ENV", "development")
APP_DEBUG = os.getenv("APP_DEBUG", "true").lower() == "true"
APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT = int(os.getenv("APP_PORT", "5050"))
FLASK_ENV = os.getenv("FLASK_ENV", "development")
FLASK_DEBUG = os.getenv("FLASK_DEBUG", "true").lower() == "true"

# =============================================================================
# SECURITY & AUTHENTICATION
# =============================================================================
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
SUPER_ADMIN_TELEGRAM_ID = int(os.getenv("SUPER_ADMIN_TELEGRAM_ID", "0"))

# Basic auth для веб-интерфейса
BASIC_AUTH_USER = os.getenv("BASIC_AUTH_USER", "admin")
BASIC_AUTH_PASS = os.getenv("BASIC_AUTH_PASS", "admin123")

# JWT Configuration
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-secret-key-change-in-production")
JWT_ACCESS_TOKEN_EXPIRES = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES", "3600"))

# Password Policy
PASSWORD_MIN_LENGTH = int(os.getenv("PASSWORD_MIN_LENGTH", "8"))
PASSWORD_MAX_LENGTH = int(os.getenv("PASSWORD_MAX_LENGTH", "64"))
PASSWORD_REQUIRE_UPPERCASE = os.getenv("PASSWORD_REQUIRE_UPPERCASE", "true").lower() == "true"
PASSWORD_REQUIRE_LOWERCASE = os.getenv("PASSWORD_REQUIRE_LOWERCASE", "true").lower() == "true"
PASSWORD_REQUIRE_DIGITS = os.getenv("PASSWORD_REQUIRE_DIGITS", "true").lower() == "true"
PASSWORD_REQUIRE_SPECIAL = os.getenv("PASSWORD_REQUIRE_SPECIAL", "true").lower() == "true"

# =============================================================================
# DATABASE CONFIGURATION
# =============================================================================
# DB_FILE — путь к файлу SQLite для legacy-кода (connection_pool, CLI, бэкапы),
# который открывает sqlite3.connect(DB_FILE). Это НЕ подставляется автоматически
# в SQLAlchemy: движок ORM берёт только DATABASE_URL из src/core/config.py.
# Для одной БД на SQLite задайте в .env один и тот же физический файл в
# DATABASE_URL (sqlite+aiosqlite:///...) и в DB_FILE (путь без префикса URL).
DB_TYPE = os.getenv("DB_TYPE", "sqlite")
DB_FILE = os.getenv("DB_FILE", str(DATABASE_DIR / "checks.db"))

# PostgreSQL Configuration
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "pdf_check_auth")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

# Database Connection Pool
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "10"))
DB_POOL_OVERFLOW = int(os.getenv("DB_POOL_OVERFLOW", "20"))
DB_POOL_TIMEOUT = int(os.getenv("DB_POOL_TIMEOUT", "30"))


# =============================================================================
# ML/AI CONFIGURATION
# =============================================================================
# MLflow Configuration
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
MLFLOW_EXPERIMENT_NAME = os.getenv("MLFLOW_EXPERIMENT_NAME", "pdf_check_auth")
MLFLOW_ARTIFACT_ROOT = os.getenv("MLFLOW_ARTIFACT_ROOT", "file://./mlflow_artifacts")

# Model Training
MIN_EXAMPLES_TO_TRAIN = int(os.getenv("MIN_EXAMPLES_TO_TRAIN", "10"))
MIN_CHECKS_FOR_TRAINING = int(os.getenv("MIN_CHECKS_FOR_TRAINING", "10"))
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.7"))
AUTO_RETRAIN_THRESHOLD = int(os.getenv("AUTO_RETRAIN_THRESHOLD", "5"))

# AI Learning System
UNCERTAIN_CONFIDENCE_THRESHOLD = float(
    os.getenv("UNCERTAIN_CONFIDENCE_THRESHOLD", "0.7")
)
ADMIN_NOTIFICATION_THRESHOLD = int(os.getenv("ADMIN_NOTIFICATION_THRESHOLD", "3"))

# Ensemble Learning
ENABLE_ENSEMBLE = os.getenv("ENABLE_ENSEMBLE", "true").lower() == "true"
UPDATE_WEIGHTS_INTERVAL = int(os.getenv("UPDATE_WEIGHTS_INTERVAL", "20"))

# Formalized Ensemble System
USE_FORMALIZED_ENSEMBLE = os.getenv("USE_FORMALIZED_ENSEMBLE", "false").lower() == "true"

# Reinforcement Learning
ENABLE_RL = os.getenv("ENABLE_RL", "true").lower() == "true"
RL_LEARNING_RATE = float(os.getenv("RL_LEARNING_RATE", "0.01"))
RL_DISCOUNT_FACTOR = float(os.getenv("RL_DISCOUNT_FACTOR", "0.9"))

# Standard AI Integration
STANDARD_AI_URL = os.getenv('STANDARD_AI_URL', 'http://localhost:8000')
STANDARD_AI_TIMEOUT = int(os.getenv('STANDARD_AI_TIMEOUT', '30'))
STANDARD_AI_ENABLED = os.getenv('STANDARD_AI_ENABLED', 'true').lower() == 'true'
STANDARD_AI_FALLBACK = os.getenv('STANDARD_AI_FALLBACK', 'true').lower() == 'true'

# =============================================================================
# MONITORING & LOGGING
# =============================================================================
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FORMAT = os.getenv("LOG_FORMAT", "json")
LOG_FILE = os.getenv("LOG_FILE", "logs/app.log")
LOG_MAX_BYTES = int(os.getenv("LOG_MAX_BYTES", "10485760"))  # 10MB
LOG_BACKUP_COUNT = int(os.getenv("LOG_BACKUP_COUNT", "5"))

# Correlation ID
ENABLE_CORRELATION_ID = os.getenv("ENABLE_CORRELATION_ID", "true").lower() == "true"

# Prometheus Metrics
PROMETHEUS_ENABLED = os.getenv("PROMETHEUS_ENABLED", "true").lower() == "true"
PROMETHEUS_PORT = int(os.getenv("PROMETHEUS_PORT", "9090"))

# =============================================================================
# PERFORMANCE MONITORING
# =============================================================================
PERFORMANCE_CHECK_INTERVAL = int(
    os.getenv("PERFORMANCE_CHECK_INTERVAL", "30")
)  # minutes
DRIFT_DETECTION_THRESHOLD = float(
    os.getenv("DRIFT_DETECTION_THRESHOLD", "0.1")
)  # 10% degradation

# =============================================================================
# FILE STORAGE
# =============================================================================
UPLOADS_DIR = os.getenv("UPLOADS_DIR", str(DATA_DIR / "uploads"))
TEMPLATES_PNG_DIR = os.getenv("TEMPLATES_PNG_DIR", str(DATA_DIR / "templates_png"))
MODEL_DIR_STR = os.getenv("MODEL_DIR", str(DATA_DIR / "models"))
MODEL_DIR = Path(MODEL_DIR_STR)
MODEL_DIR.mkdir(parents=True, exist_ok=True)
MODEL_FILE = os.getenv("MODEL_FILE", str(MODEL_DIR / "auth_model.pt"))
SCALER_FILE = os.getenv("SCALER_FILE", str(MODEL_DIR / "scaler.joblib"))

# S3 Configuration (for production)
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "")
S3_REGION = os.getenv("S3_REGION", "us-east-1")
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")

# =============================================================================
# REDIS CONFIGURATION
# =============================================================================
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")

# =============================================================================
# EMAIL CONFIGURATION
# =============================================================================
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_TLS = os.getenv("SMTP_TLS", "true").lower() == "true"

# =============================================================================
# FRONTEND CONFIGURATION
# =============================================================================
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")
API_URL = os.getenv("API_URL", "http://localhost:5050")

# =============================================================================
# DOCKER CONFIGURATION
# =============================================================================
DOCKER_REGISTRY = os.getenv("DOCKER_REGISTRY", "")
DOCKER_IMAGE_TAG = os.getenv("DOCKER_IMAGE_TAG", "latest")

# =============================================================================
# DEVELOPMENT SETTINGS
# =============================================================================
DEBUG = os.getenv("DEBUG", "true").lower() == "true"
AUTO_RELOAD = os.getenv("AUTO_RELOAD", "true").lower() == "true"
ENABLE_PROFILING = os.getenv("ENABLE_PROFILING", "false").lower() == "true"

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================
def get_database_url() -> str:
    """Get database URL based on configuration."""
    if DB_TYPE == "postgresql":
        return f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    else:
        # Ensure DB_FILE is absolute path
        if os.path.isabs(DB_FILE):
            db_path = Path(DB_FILE)
        else:
            # If relative, use DATABASE_DIR
            db_path = DATABASE_DIR / DB_FILE if DB_FILE != "checks.db" else DATABASE_DIR / "checks.db"
        return f"sqlite:///{db_path}"

def is_production() -> bool:
    """Check if running in production environment."""
    return APP_ENV.lower() == "production"

def is_development() -> bool:
    """Check if running in development environment."""
    return APP_ENV.lower() == "development"


# =============================================================================
# GAMIFICATION & ACHIEVEMENTS CONFIGURATION
# =============================================================================

# Achievement System
ACHIEVEMENT_SYSTEM_ENABLED = os.getenv("ACHIEVEMENT_SYSTEM_ENABLED", "true").lower() == "true"
ACHIEVEMENT_NOTIFICATION_ENABLED = os.getenv("ACHIEVEMENT_NOTIFICATION_ENABLED", "true").lower() == "true"
ACHIEVEMENT_NOTIFICATION_DELAY = int(os.getenv("ACHIEVEMENT_NOTIFICATION_DELAY", "5"))  # seconds

# Achievement Types
ACHIEVEMENT_TYPES = {
    "first_check": {
        "title": "Первый чек",
        "description": "Загрузите первый чек для анализа",
        "icon": "🎯",
        "points": 10,
        "rarity": "common"
    },
    "authentic_master": {
        "title": "Мастер подлинности",
        "description": "Загрузите 10 подлинных чеков",
        "icon": "✅",
        "points": 50,
        "rarity": "uncommon"
    },
    "power_user": {
        "title": "Активный пользователь",
        "description": "Загрузите 50 чеков",
        "icon": "⚡",
        "points": 100,
        "rarity": "rare"
    },
    "company_builder": {
        "title": "Строитель компании",
        "description": "Создайте компанию",
        "icon": "🏢",
        "points": 25,
        "rarity": "uncommon"
    },
    "quality_controller": {
        "title": "Контролер качества",
        "description": "Достигните 80% подлинных чеков",
        "icon": "🔍",
        "points": 75,
        "rarity": "rare"
    }
}

# Rating System
RATING_SYSTEM_ENABLED = os.getenv("RATING_SYSTEM_ENABLED", "true").lower() == "true"
RATING_UPDATE_INTERVAL = int(os.getenv("RATING_UPDATE_INTERVAL", "3600"))  # seconds
RATING_LEADERBOARD_SIZE = int(os.getenv("RATING_LEADERBOARD_SIZE", "10"))

# Rating Weights
RATING_WEIGHTS = {
    "quality": float(os.getenv("RATING_WEIGHT_QUALITY", "0.30")),
    "activity": float(os.getenv("RATING_WEIGHT_ACTIVITY", "0.25")),
    "efficiency": float(os.getenv("RATING_WEIGHT_EFFICIENCY", "0.20")),
    "consistency": float(os.getenv("RATING_WEIGHT_CONSISTENCY", "0.15")),
    "achievements": float(os.getenv("RATING_WEIGHT_ACHIEVEMENTS", "0.10"))
}

# Company Rating Weights
COMPANY_RATING_WEIGHTS = {
    "quality": float(os.getenv("COMPANY_RATING_WEIGHT_QUALITY", "0.25")),
    "activity": float(os.getenv("COMPANY_RATING_WEIGHT_ACTIVITY", "0.20")),
    "efficiency": float(os.getenv("COMPANY_RATING_WEIGHT_EFFICIENCY", "0.15")),
    "consistency": float(os.getenv("COMPANY_RATING_WEIGHT_CONSISTENCY", "0.15")),
    "team": float(os.getenv("COMPANY_RATING_WEIGHT_TEAM", "0.25"))
}

# Progress Tracking
PROGRESS_TRACKING_ENABLED = os.getenv("PROGRESS_TRACKING_ENABLED", "true").lower() == "true"
PROGRESS_UPDATE_INTERVAL = int(os.getenv("PROGRESS_UPDATE_INTERVAL", "300"))  # seconds
PROGRESS_NOTIFICATION_ENABLED = os.getenv("PROGRESS_NOTIFICATION_ENABLED", "true").lower() == "true"

# Statistics
STATISTICS_ENABLED = os.getenv("STATISTICS_ENABLED", "true").lower() == "true"
STATISTICS_UPDATE_INTERVAL = int(os.getenv("STATISTICS_UPDATE_INTERVAL", "1800"))  # seconds
STATISTICS_RETENTION_DAYS = int(os.getenv("STATISTICS_RETENTION_DAYS", "365"))

# Leaderboard
LEADERBOARD_ENABLED = os.getenv("LEADERBOARD_ENABLED", "true").lower() == "true"
LEADERBOARD_UPDATE_INTERVAL = int(os.getenv("LEADERBOARD_UPDATE_INTERVAL", "3600"))  # seconds
LEADERBOARD_SIZE = int(os.getenv("LEADERBOARD_SIZE", "10"))
LEADERBOARD_PERIODS = ["today", "week", "month", "quarter", "year", "all"]

# Gamification Limits
MAX_ACHIEVEMENTS_PER_USER = int(os.getenv("MAX_ACHIEVEMENTS_PER_USER", "100"))
MAX_ACHIEVEMENT_NOTIFICATIONS_PER_DAY = int(os.getenv("MAX_ACHIEVEMENT_NOTIFICATIONS_PER_DAY", "5"))
MAX_RATING_HISTORY_DAYS = int(os.getenv("MAX_RATING_HISTORY_DAYS", "90"))

# Achievement Conditions
ACHIEVEMENT_CONDITIONS = {
    "first_check": {"total_checks": 1},
    "authentic_master": {"authentic_checks": 10},
    "power_user": {"total_checks": 50},
    "company_builder": {"companies_created": 1},
    "quality_controller": {"authenticity_rate": 0.8}
}

# Rating Thresholds
RATING_THRESHOLDS = {
    "excellent": 90.0,
    "good": 75.0,
    "average": 60.0,
    "below_average": 40.0,
    "poor": 0.0
}

# Progress Indicators
PROGRESS_INDICATORS = {
    "checks": {"min": 0, "max": 1000, "step": 10},
    "authenticity": {"min": 0.0, "max": 1.0, "step": 0.1},
    "activity": {"min": 0, "max": 365, "step": 1},
    "efficiency": {"min": 0.0, "max": 1.0, "step": 0.05},
    "consistency": {"min": 0.0, "max": 1.0, "step": 0.05}
}

# Allow importing submodules as `src.config.seed` by treating this module as a package
try:
    __path__ = [str(Path(__file__).parent / "config")]
except Exception:
    pass

# Notification Settings
GAMIFICATION_NOTIFICATIONS = {
    "achievement_earned": True,
    "rating_updated": True,
    "leaderboard_position": True,
    "progress_milestone": True,
    "streak_achievement": True
}
