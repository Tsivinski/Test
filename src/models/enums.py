"""Enums для моделей."""
import enum

class UserRole(str, enum.Enum):
    USER = "user"
    VIP = "vip"
    ADMIN = "admin"

class ProcessingStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class AuthenticityStatus(str, enum.Enum):
    AUTHENTIC = "authentic"
    SUSPICIOUS = "suspicious"
    FAKE = "fake"
    UNKNOWN = "unknown"

class DocumentLabelType(str, enum.Enum):
    ORIGINAL = "original"
    FAKE = "fake"
    UNKNOWN = "unknown"

class ModelStatus(str, enum.Enum):
    TRAINING = "training"
    TESTING = "testing"
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    ARCHIVED = "archived"

class ModelType(str, enum.Enum):
    PYTORCH = "pytorch"
    ONNX = "onnx"
    TORCHSCRIPT = "torchscript"

class NotificationType(str, enum.Enum):
    DOCUMENT_PROCESSED = "document_processed"
    DOCUMENT_FAILED = "document_failed"
    BATCH_COMPLETED = "batch_completed"
    SYSTEM_ALERT = "system_alert"
    USER_ACTION = "user_action"

class ExportFormat(str, enum.Enum):
    PDF = "pdf"
    EXCEL = "excel"
    JSON = "json"
    CSV = "csv"

class ExportJobStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class BatchJobStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class AuditAction(str, enum.Enum):
    ROLE_CHANGED = "role_changed"
    USER_BLOCKED = "user_blocked"
    USER_UNBLOCKED = "user_unblocked"
    SETTINGS_UPDATED = "settings_updated"
    API_KEY_CREATED = "api_key_created"
    API_KEY_REVOKED = "api_key_revoked"
    DOCUMENT_DELETED = "document_deleted"
    MODEL_ACTIVATED = "model_activated"
    PASSWORD_CHANGED = "password_changed"
    TELEGRAM_LINKED = "telegram_linked"

class LogLevel(str, enum.Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"

