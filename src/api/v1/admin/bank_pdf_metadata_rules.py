"""Admin CRUD: bank_pdf_metadata_allowlist + cache refresh."""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from src.api.dependencies.rbac import require_role
from src.db.database import get_db
from src.models import BankPdfMetadataAllowlist, User
from src.services.pdf_metadata_allowlist_cache import refresh_pdf_metadata_allowlist_from_db

router = APIRouter(prefix="/admin/bank-pdf-metadata-rules", tags=["admin", "pdf-metadata"])

_MAX_PATTERN = 2000
_ALLOWED_CHANNEL = frozenset({"any", "desktop", "ios"})
_ALLOWED_FIELD = frozenset({"producer", "creator", "both", "producer_or_creator"})
_ALLOWED_MATCH = frozenset({"substring", "regex"})


class RuleCreate(BaseModel):
    bank_key: str = Field(..., min_length=1, max_length=200)
    channel: str = "any"
    field: str = "producer"
    match_kind: str = "substring"
    pattern: str = Field(..., min_length=1, max_length=_MAX_PATTERN)
    priority: int = 0
    enabled: bool = True
    comment: str | None = None

    @field_validator("bank_key")
    @classmethod
    def strip_bank(cls, v: str) -> str:
        s = (v or "").strip()
        if not s:
            raise ValueError("bank_key empty")
        return s

    @field_validator("pattern")
    @classmethod
    def strip_pattern(cls, v: str) -> str:
        s = (v or "").strip()
        if not s:
            raise ValueError("pattern empty")
        return s

    @field_validator("channel")
    @classmethod
    def ch(cls, v: str) -> str:
        s = (v or "any").lower()
        if s not in _ALLOWED_CHANNEL:
            raise ValueError("invalid channel")
        return s

    @field_validator("field")
    @classmethod
    def fd(cls, v: str) -> str:
        s = (v or "producer").lower()
        if s not in _ALLOWED_FIELD:
            raise ValueError("invalid field")
        return s

    @field_validator("match_kind")
    @classmethod
    def mk(cls, v: str) -> str:
        s = (v or "substring").lower()
        if s not in _ALLOWED_MATCH:
            raise ValueError("invalid match_kind")
        return s


class RulePatch(BaseModel):
    bank_key: str | None = Field(None, min_length=1, max_length=200)
    channel: str | None = None
    field: str | None = None
    match_kind: str | None = None
    pattern: str | None = Field(None, min_length=1, max_length=_MAX_PATTERN)
    priority: int | None = None
    enabled: bool | None = None
    comment: str | None = None


def _validate_regex(pattern: str) -> None:
    try:
        re.compile(pattern)
    except re.error as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"error": "invalid_regex", "message": str(e)},
        ) from e


def _serialize(r: BankPdfMetadataAllowlist) -> dict[str, Any]:
    return {
        "id": r.id,
        "bank_key": r.bank_key,
        "channel": r.channel,
        "field": r.field,
        "match_kind": r.match_kind,
        "pattern": r.pattern,
        "priority": int(r.priority or 0),
        "enabled": bool(r.enabled),
        "comment": r.comment,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        "updated_by_user_id": r.updated_by_user_id,
    }


@router.get("/")
def list_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
    bank_key: str | None = None,
    enabled: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    q = db.query(BankPdfMetadataAllowlist)
    if bank_key:
        q = q.filter(BankPdfMetadataAllowlist.bank_key == bank_key.strip())
    if enabled is not None:
        q = q.filter(BankPdfMetadataAllowlist.enabled.is_(enabled))
    total = q.count()
    offset = (page - 1) * page_size
    rows = (
        q.order_by(
            BankPdfMetadataAllowlist.priority.desc(),
            BankPdfMetadataAllowlist.id.asc(),
        )
        .offset(offset)
        .limit(page_size)
        .all()
    )
    return {"items": [_serialize(r) for r in rows], "total": int(total)}


@router.get("/{rule_id}")
def get_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    r = db.get(BankPdfMetadataAllowlist, rule_id)
    if not r:
        raise HTTPException(status_code=404, detail="Not found")
    return _serialize(r)


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_rule(
    body: RuleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    if body.match_kind == "regex":
        _validate_regex(body.pattern)
    r = BankPdfMetadataAllowlist(
        bank_key=body.bank_key,
        channel=body.channel,
        field=body.field,
        match_kind=body.match_kind,
        pattern=body.pattern,
        priority=body.priority,
        enabled=body.enabled,
        comment=body.comment,
        updated_by_user_id=current_user.id,
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    refresh_pdf_metadata_allowlist_from_db(db)
    return _serialize(r)


@router.patch("/{rule_id}")
def patch_rule(
    rule_id: int,
    body: RulePatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    r = db.get(BankPdfMetadataAllowlist, rule_id)
    if not r:
        raise HTTPException(status_code=404, detail="Not found")
    data = body.model_dump(exclude_unset=True)
    if "bank_key" in data and data["bank_key"] is not None:
        r.bank_key = str(data["bank_key"]).strip()
    if "channel" in data and data["channel"] is not None:
        ch = str(data["channel"]).lower()
        if ch not in _ALLOWED_CHANNEL:
            raise HTTPException(422, detail="invalid channel")
        r.channel = ch
    if "field" in data and data["field"] is not None:
        fd = str(data["field"]).lower()
        if fd not in _ALLOWED_FIELD:
            raise HTTPException(422, detail="invalid field")
        r.field = fd
    if "match_kind" in data and data["match_kind"] is not None:
        mk = str(data["match_kind"]).lower()
        if mk not in _ALLOWED_MATCH:
            raise HTTPException(422, detail="invalid match_kind")
        r.match_kind = mk
    if "pattern" in data and data["pattern"] is not None:
        r.pattern = str(data["pattern"]).strip()
    if "priority" in data and data["priority"] is not None:
        r.priority = int(data["priority"])
    if "enabled" in data and data["enabled"] is not None:
        r.enabled = bool(data["enabled"])
    if "comment" in data:
        r.comment = data["comment"]
    mk = r.match_kind
    if mk == "regex":
        _validate_regex(r.pattern)
    r.updated_by_user_id = current_user.id
    db.commit()
    db.refresh(r)
    refresh_pdf_metadata_allowlist_from_db(db)
    return _serialize(r)


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    r = db.get(BankPdfMetadataAllowlist, rule_id)
    if not r:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(r)
    db.commit()
    refresh_pdf_metadata_allowlist_from_db(db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
