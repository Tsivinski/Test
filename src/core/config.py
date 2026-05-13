"""Application configuration."""
import os
from pathlib import Path
from typing import Optional

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
    
    # Application
    APP_NAME: str = "PDF Check Auth"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = Field(
        default=False,
        validation_alias=AliasChoices("DEBUG", "APP_DEBUG"),
    )
    ENVIRONMENT: str = Field(
        default="production",
        validation_alias=AliasChoices("ENVIRONMENT", "APP_ENV"),
    )
    
    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_PREFIX: str = "/api/v1"
    
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://user:password@localhost:5432/pdf_check_auth"
    DATABASE_ECHO: bool = False
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Telegram Bot (в .env чаще TELEGRAM_TOKEN — см. src/config.py и бот)
    TELEGRAM_BOT_TOKEN: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("TELEGRAM_BOT_TOKEN", "TELEGRAM_TOKEN"),
    )
    SUPER_ADMIN_TELEGRAM_ID: Optional[int] = None
    
    # Security
    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # ML Settings
    ML_MODEL_PATH: Path = Path("data/models")
    ML_CONFIDENCE_THRESHOLD: float = 0.7
    ML_MIN_EXAMPLES_TO_TRAIN: int = 50
    USE_ONNX_INFERENCE: bool = True
    
    # OCR Settings
    OCR_PRIMARY_ENGINE: str = "tesseract"
    OCR_FALLBACK_ENGINES: str = "easyocr,paddleocr"
    OCR_CONFIDENCE_THRESHOLD: float = 0.7
    
    # File Upload
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024  # 10MB
    UPLOAD_DIR: Path = Path("data/uploads")
    ALLOWED_EXTENSIONS: str = "pdf"
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: Path = Path("logs/app.log")
    LOG_FORMAT: str = "json"
    
    # Monitoring
    PROMETHEUS_PORT: int = 9090
    ENABLE_METRICS: bool = True
    
    # Reference templates / ROI (addendum: default off until calibrated)
    ENABLE_REFERENCE_TEMPLATE_LAYOUT: bool = False
    ENABLE_ROI_HEATMAP_FUSION: bool = False
    REFERENCE_TEMPLATE_MAX_N: int = 5
    REFERENCE_TEMPLATE_W_PHASH: float = 0.5
    REFERENCE_TEMPLATE_W_SSIM: float = 0.5
    REFERENCE_TEMPLATE_PHASH_MAX_NORM: int = 16
    REFERENCE_TEMPLATE_LAYOUT_SCORE_THRESHOLD: float = 0.55

    # MLflow
    MLFLOW_TRACKING_URI: str = "http://localhost:5000"
    MLFLOW_EXPERIMENT_NAME: str = "pdf_check_auth"
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Create directories
        self.ML_MODEL_PATH.mkdir(parents=True, exist_ok=True)
        self.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        self.LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()

