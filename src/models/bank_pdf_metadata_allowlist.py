"""Глобальный allowlist Creator/Producer PDF по банку (админ, без per-company)."""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    String,
    Text,
    TIMESTAMP,
    Index,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from src.db.database import Base


class BankPdfMetadataAllowlist(Base):
    __tablename__ = "bank_pdf_metadata_allowlist"

    id = Column(Integer, primary_key=True, autoincrement=True)
    bank_key = Column(String(200), nullable=False, index=True)
    # any | desktop | ios
    channel = Column(String(20), nullable=False, server_default="any")
    # producer | creator | both | producer_or_creator
    field = Column(String(40), nullable=False, server_default="producer")
    # substring | regex
    match_kind = Column(String(20), nullable=False, server_default="substring")
    pattern = Column(Text, nullable=False)
    priority = Column(Integer, nullable=False, server_default="0")
    enabled = Column(Boolean, nullable=False, server_default="1")
    comment = Column(Text, nullable=True)
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now())
    updated_at = Column(
        TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now()
    )
    updated_by_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    updated_by = relationship("User", foreign_keys=[updated_by_user_id])

    __table_args__ = (
        CheckConstraint(
            "channel IN ('any','desktop','ios')", name="ck_bank_pdf_meta_channel"
        ),
        CheckConstraint(
            "field IN ('producer','creator','both','producer_or_creator')",
            name="ck_bank_pdf_meta_field",
        ),
        CheckConstraint(
            "match_kind IN ('substring','regex')", name="ck_bank_pdf_meta_match_kind"
        ),
        Index("ix_bank_pdf_meta_bank_enabled_channel", "bank_key", "enabled", "channel"),
    )

    def to_cache_dict(self) -> dict:
        return {
            "id": self.id,
            "bank_key": self.bank_key,
            "channel": self.channel,
            "field": self.field,
            "match_kind": self.match_kind,
            "pattern": self.pattern,
            "priority": int(self.priority or 0),
            "enabled": bool(self.enabled),
        }
