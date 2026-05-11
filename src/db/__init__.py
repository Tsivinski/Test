"""Database utilities. Legacy bot/ML API подгружается лениво, чтобы избежать цикла с models."""
from src.db.database import (
    Base,
    engine,
    async_engine,
    SessionLocal,
    AsyncSessionLocal,
    get_db,
    get_async_db,
)
from src.db.session import CRUDBase

_LEGACY_NAMES = frozenset(
    {
        "add_user",
        "create_company",
        "get_active_model_version",
        "get_all_companies",
        "get_all_labeled",
        "get_checks_optimized",
        "get_company_admin",
        "get_company_by_id",
        "get_company_by_name",
        "get_company_checks",
        "get_user_checks_compat",
        "get_company_statistics",
        "get_conn",
        "get_db_connection",
        "get_labeled_checks_count",
        "get_model_weights",
        "get_placeholder",
        "get_recent_corrections",
        "get_recent_labeled_checks",
        "get_recent_performance_metrics",
        "get_stats_optimized",
        "get_uncertain_predictions",
        "get_user_by_telegram",
        "get_user_checks",
        "init_db",
        "log_correction_event",
        "log_performance_metrics",
        "log_prediction",
        "log_retraining_event",
        "mark_prediction_corrected",
        "save_check",
        "save_model_version",
        "set_check_label",
        "set_company_admin",
        "update_model_weights",
        "update_notification_settings",
        "update_user_company",
    }
)


def __getattr__(name: str):
    if name in _LEGACY_NAMES:
        from src.db import legacy_bot_api as _legacy

        return getattr(_legacy, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(
        set(globals()) | set(_LEGACY_NAMES) | {"__getattr__", "__dir__"}
    )


__all__ = [
    "Base",
    "engine",
    "async_engine",
    "SessionLocal",
    "AsyncSessionLocal",
    "get_db",
    "get_async_db",
    "CRUDBase",
] + sorted(_LEGACY_NAMES)
