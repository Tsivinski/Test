"""
In-memory cache for PDF Creator/Producer allowlist rules (per-bank).

Populated from DB on API startup and after admin CRUD (P02).
"""
from __future__ import annotations

import threading
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

_lock = threading.Lock()
_rules: list[dict[str, Any]] = []
_version: int = 0


def get_cached_pdf_metadata_allowlist_rules() -> list[dict[str, Any]]:
    """Thread-safe snapshot of cached rules (copy)."""
    with _lock:
        return list(_rules)


def set_pdf_metadata_allowlist_rules_for_tests(rules: list[dict[str, Any]] | None) -> None:
    """Replace cache (used by unit tests)."""
    global _rules, _version
    with _lock:
        _rules = list(rules or [])
        _version += 1


def replace_pdf_metadata_allowlist_rules(rules: list[dict[str, Any]]) -> None:
    """Replace entire cache (e.g. after reload from DB)."""
    global _rules, _version
    with _lock:
        _rules = list(rules)
        _version += 1


def invalidate_pdf_metadata_allowlist_cache() -> None:
    """Clear cached rules (call after admin CRUD when DB is wired)."""
    replace_pdf_metadata_allowlist_rules([])


def cache_version() -> int:
    with _lock:
        return _version


def refresh_pdf_metadata_allowlist_from_db(db: "Session") -> None:
    """Reload enabled rules from ORM into the process cache (priority desc)."""
    from src.models.bank_pdf_metadata_allowlist import BankPdfMetadataAllowlist

    rows = (
        db.query(BankPdfMetadataAllowlist)
        .filter(BankPdfMetadataAllowlist.enabled.is_(True))
        .order_by(
            BankPdfMetadataAllowlist.priority.desc(),
            BankPdfMetadataAllowlist.id.asc(),
        )
        .all()
    )
    replace_pdf_metadata_allowlist_rules([r.to_cache_dict() for r in rows])
