"""Admin CRUD: reference receipt PDF templates + ROI."""
from __future__ import annotations

from typing import Any

import fitz
import shutil
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.api.dependencies.rbac import require_role
from src.db.database import get_db
from src.models import ReferenceReceiptTemplate, ReferenceTemplateRoi, User
from src.services.file_storage import FileStorageService

router = APIRouter(prefix="/admin/reference-receipt-templates", tags=["admin", "reference-templates"])

_ALLOWED_ROI_TYPES = frozenset(
    {
        "model_attention",
        "stamp_required",
        "field_hint_amount",
        "field_hint_issuer",
        "field_hint_status",
        "custom",
    }
)


def _serialize_template(t: ReferenceReceiptTemplate, include_rois: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": t.id,
        "bank_key": t.bank_key,
        "display_name": t.display_name,
        "slug": t.slug,
        "storage_key": t.storage_key,
        "file_sha256": t.file_sha256,
        "page_count": int(t.page_count or 1),
        "is_active": bool(t.is_active),
        "notes": t.notes,
        "roi_version": int(t.roi_version or 1),
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
        "created_by_user_id": t.created_by_user_id,
    }
    if include_rois:
        out["rois"] = [_serialize_roi(r) for r in (t.rois or [])]
    return out


def _serialize_roi(r: ReferenceTemplateRoi) -> dict[str, Any]:
    return {
        "id": r.id,
        "template_id": r.template_id,
        "page_index": int(r.page_index or 0),
        "x0": float(r.x0),
        "y0": float(r.y0),
        "x1": float(r.x1),
        "y1": float(r.y1),
        "roi_type": r.roi_type,
        "label": r.label,
        "meta_json": r.meta_json,
    }


class TemplatePatch(BaseModel):
    display_name: str | None = Field(None, min_length=1, max_length=300)
    slug: str | None = Field(None, max_length=120)
    notes: str | None = None
    is_active: bool | None = None


class RoiCreate(BaseModel):
    page_index: int = 0
    x0: float = Field(..., ge=0, le=1)
    y0: float = Field(..., ge=0, le=1)
    x1: float = Field(..., ge=0, le=1)
    y1: float = Field(..., ge=0, le=1)
    roi_type: str = "custom"
    label: str | None = Field(None, max_length=200)
    meta_json: dict[str, Any] | None = None


class RoiPatch(BaseModel):
    page_index: int | None = None
    x0: float | None = Field(None, ge=0, le=1)
    y0: float | None = Field(None, ge=0, le=1)
    x1: float | None = Field(None, ge=0, le=1)
    y1: float | None = Field(None, ge=0, le=1)
    roi_type: str | None = None
    label: str | None = None
    meta_json: dict[str, Any] | None = None


@router.get("/")
def list_templates(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
    bank_key: str | None = None,
    q: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
):
    query = db.query(ReferenceReceiptTemplate)
    if bank_key:
        query = query.filter(ReferenceReceiptTemplate.bank_key == bank_key.strip())
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        query = query.filter(func.lower(ReferenceReceiptTemplate.display_name).like(like))
    total = query.count()
    offset = (page - 1) * page_size
    rows = (
        query.order_by(ReferenceReceiptTemplate.updated_at.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )
    return {
        "items": [_serialize_template(t, include_rois=False) for t in rows],
        "total": int(total),
    }


@router.get("/{template_id}")
def get_template(
    template_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    t = db.get(ReferenceReceiptTemplate, template_id)
    if not t:
        raise HTTPException(404, detail="Not found")
    return _serialize_template(t, include_rois=True)


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_template(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
    bank_key: str = Form(...),
    display_name: str = Form(...),
    slug: str | None = Form(None),
    notes: str | None = Form(None),
    file: UploadFile = File(...),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(422, detail="PDF file required")
    bk = (bank_key or "").strip()
    dn = (display_name or "").strip()
    if not bk or not dn:
        raise HTTPException(422, detail="bank_key and display_name required")
    fs = FileStorageService()
    tpl = ReferenceReceiptTemplate(
        bank_key=bk[:200],
        display_name=dn[:300],
        slug=(slug or "").strip()[:120] or None,
        storage_key="",
        file_sha256="",
        page_count=1,
        is_active=True,
        notes=notes,
        created_by_user_id=current_user.id,
    )
    db.add(tpl)
    db.flush()
    tpl.storage_key = fs.reference_template_storage_key(tpl.id)
    dest = fs.get_reference_template_pdf_path(tpl.id)
    try:
        with dest.open("wb") as out:
            shutil.copyfileobj(file.file, out)
    finally:
        await file.close()
    tpl.file_sha256 = fs.calculate_file_hash(dest)
    try:
        doc = fitz.open(dest)
        tpl.page_count = max(1, int(doc.page_count or 1))
        doc.close()
    except Exception:
        tpl.page_count = 1
    db.commit()
    db.refresh(tpl)
    return _serialize_template(tpl, include_rois=True)


@router.patch("/{template_id}")
def patch_template(
    template_id: int,
    body: TemplatePatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    t = db.get(ReferenceReceiptTemplate, template_id)
    if not t:
        raise HTTPException(404, detail="Not found")
    data = body.model_dump(exclude_unset=True)
    if "display_name" in data and data["display_name"] is not None:
        t.display_name = str(data["display_name"]).strip()[:300]
    if "slug" in data:
        t.slug = (str(data["slug"]).strip()[:120] if data["slug"] else None)
    if "notes" in data:
        t.notes = data["notes"]
    if "is_active" in data and data["is_active"] is not None:
        t.is_active = bool(data["is_active"])
    db.commit()
    db.refresh(t)
    return _serialize_template(t, include_rois=True)


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(
    template_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    t = db.get(ReferenceReceiptTemplate, template_id)
    if not t:
        raise HTTPException(404, detail="Not found")
    fs = FileStorageService()
    d = fs.get_reference_template_dir(template_id)
    db.delete(t)
    db.commit()
    if d.is_dir():
        shutil.rmtree(d, ignore_errors=True)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{template_id}/rois", status_code=status.HTTP_201_CREATED)
def add_roi(
    template_id: int,
    body: RoiCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    t = db.get(ReferenceReceiptTemplate, template_id)
    if not t:
        raise HTTPException(404, detail="Not found")
    rt = (body.roi_type or "custom").strip()
    if rt not in _ALLOWED_ROI_TYPES:
        raise HTTPException(422, detail="invalid roi_type")
    r = ReferenceTemplateRoi(
        template_id=t.id,
        page_index=int(body.page_index or 0),
        x0=float(body.x0),
        y0=float(body.y0),
        x1=float(body.x1),
        y1=float(body.y1),
        roi_type=rt,
        label=body.label,
        meta_json=body.meta_json,
    )
    db.add(r)
    t.roi_version = int(t.roi_version or 1) + 1
    db.commit()
    db.refresh(r)
    return _serialize_roi(r)


@router.patch("/rois/{roi_id}")
def patch_roi(
    roi_id: int,
    body: RoiPatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    r = db.get(ReferenceTemplateRoi, roi_id)
    if not r:
        raise HTTPException(404, detail="Not found")
    t = db.get(ReferenceReceiptTemplate, r.template_id)
    data = body.model_dump(exclude_unset=True)
    if "page_index" in data and data["page_index"] is not None:
        r.page_index = int(data["page_index"])
    for k in ("x0", "y0", "x1", "y1"):
        if k in data and data[k] is not None:
            setattr(r, k, float(data[k]))
    if "roi_type" in data and data["roi_type"] is not None:
        s = str(data["roi_type"]).strip()
        if s not in _ALLOWED_ROI_TYPES:
            raise HTTPException(422, detail="invalid roi_type")
        r.roi_type = s
    if "label" in data:
        r.label = data["label"]
    if "meta_json" in data:
        r.meta_json = data["meta_json"]
    if t:
        t.roi_version = int(t.roi_version or 1) + 1
    db.commit()
    db.refresh(r)
    return _serialize_roi(r)


@router.delete("/rois/{roi_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_roi(
    roi_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    r = db.get(ReferenceTemplateRoi, roi_id)
    if not r:
        raise HTTPException(404, detail="Not found")
    tid = r.template_id
    t = db.get(ReferenceReceiptTemplate, tid)
    db.delete(r)
    if t:
        t.roi_version = int(t.roi_version or 1) + 1
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
