"""Эталонный PDF чека по банку (не путать с bank_templates по ключевым словам)."""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    TIMESTAMP,
    Index,
    CheckConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from src.db.database import Base
from src.db.json_type import JsonData


class ReferenceReceiptTemplate(Base):
    __tablename__ = "reference_receipt_templates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    bank_key = Column(String(200), nullable=False, index=True)
    display_name = Column(String(300), nullable=False)
    slug = Column(String(120), nullable=True)
    storage_key = Column(String(500), nullable=False)
    file_sha256 = Column(String(64), nullable=False)
    page_count = Column(Integer, nullable=False, server_default="1")
    is_active = Column(Boolean, nullable=False, server_default="1")
    notes = Column(Text, nullable=True)
    roi_version = Column(Integer, nullable=False, server_default="1")
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now())
    updated_at = Column(
        TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now()
    )
    created_by_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    rois = relationship(
        "ReferenceTemplateRoi",
        back_populates="template",
        cascade="all, delete-orphan",
        order_by="ReferenceTemplateRoi.page_index, ReferenceTemplateRoi.id",
    )
    created_by = relationship("User", foreign_keys=[created_by_user_id])

    __table_args__ = (Index("ix_ref_tpl_bank_active", "bank_key", "is_active"),)


class ReferenceTemplateRoi(Base):
    __tablename__ = "reference_template_rois"

    id = Column(Integer, primary_key=True, autoincrement=True)
    template_id = Column(
        Integer,
        ForeignKey("reference_receipt_templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_index = Column(Integer, nullable=False, server_default="0")
    x0 = Column(Float, nullable=False)
    y0 = Column(Float, nullable=False)
    x1 = Column(Float, nullable=False)
    y1 = Column(Float, nullable=False)
    # model_attention | stamp_required | field_hint_* | custom
    roi_type = Column(String(64), nullable=False, server_default="custom")
    label = Column(String(200), nullable=True)
    meta_json = Column(JsonData, nullable=True)
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now())
    updated_at = Column(
        TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    template = relationship("ReferenceReceiptTemplate", back_populates="rois")

    __table_args__ = (
        CheckConstraint("x0 >= 0 AND x0 <= 1", name="ck_ref_roi_x0"),
        CheckConstraint("y0 >= 0 AND y0 <= 1", name="ck_ref_roi_y0"),
        CheckConstraint("x1 >= 0 AND x1 <= 1", name="ck_ref_roi_x1"),
        CheckConstraint("y1 >= 0 AND y1 <= 1", name="ck_ref_roi_y1"),
        Index("ix_ref_roi_template_page", "template_id", "page_index"),
    )
