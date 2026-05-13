"""P01: bank_pdf_metadata_allowlist, reference_receipt_templates, reference_template_rois.

Revision ID: 0002_ref_templates
Revises: 0001_baseline
Create Date: 2026-05-13
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_ref_templates"
down_revision: Union[str, None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "bank_pdf_metadata_allowlist",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bank_key", sa.String(length=200), nullable=False),
        sa.Column("channel", sa.String(length=20), server_default="any", nullable=False),
        sa.Column("field", sa.String(length=40), server_default="producer", nullable=False),
        sa.Column("match_kind", sa.String(length=20), server_default="substring", nullable=False),
        sa.Column("pattern", sa.Text(), nullable=False),
        sa.Column("priority", sa.Integer(), server_default="0", nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_by_user_id", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            "channel IN ('any','desktop','ios')", name="ck_bank_pdf_meta_channel"
        ),
        sa.CheckConstraint(
            "field IN ('producer','creator','both','producer_or_creator')",
            name="ck_bank_pdf_meta_field",
        ),
        sa.CheckConstraint(
            "match_kind IN ('substring','regex')", name="ck_bank_pdf_meta_match_kind"
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_bank_pdf_metadata_allowlist_bank_key",
        "bank_pdf_metadata_allowlist",
        ["bank_key"],
        unique=False,
    )
    op.create_index(
        "ix_bank_pdf_meta_bank_enabled_channel",
        "bank_pdf_metadata_allowlist",
        ["bank_key", "enabled", "channel"],
        unique=False,
    )

    op.create_table(
        "reference_receipt_templates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bank_key", sa.String(length=200), nullable=False),
        sa.Column("display_name", sa.String(length=300), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=True),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("page_count", sa.Integer(), server_default="1", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("roi_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_reference_receipt_templates_bank_key",
        "reference_receipt_templates",
        ["bank_key"],
        unique=False,
    )
    op.create_index(
        "ix_ref_tpl_bank_active",
        "reference_receipt_templates",
        ["bank_key", "is_active"],
        unique=False,
    )

    op.create_table(
        "reference_template_rois",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("template_id", sa.Integer(), nullable=False),
        sa.Column("page_index", sa.Integer(), server_default="0", nullable=False),
        sa.Column("x0", sa.Float(), nullable=False),
        sa.Column("y0", sa.Float(), nullable=False),
        sa.Column("x1", sa.Float(), nullable=False),
        sa.Column("y1", sa.Float(), nullable=False),
        sa.Column("roi_type", sa.String(length=64), server_default="custom", nullable=False),
        sa.Column("label", sa.String(length=200), nullable=True),
        sa.Column("meta_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("x0 >= 0 AND x0 <= 1", name="ck_ref_roi_x0"),
        sa.CheckConstraint("y0 >= 0 AND y0 <= 1", name="ck_ref_roi_y0"),
        sa.CheckConstraint("x1 >= 0 AND x1 <= 1", name="ck_ref_roi_x1"),
        sa.CheckConstraint("y1 >= 0 AND y1 <= 1", name="ck_ref_roi_y1"),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["reference_receipt_templates.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_reference_template_rois_template_id",
        "reference_template_rois",
        ["template_id"],
        unique=False,
    )
    op.create_index(
        "ix_ref_roi_template_page",
        "reference_template_rois",
        ["template_id", "page_index"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_ref_roi_template_page", table_name="reference_template_rois")
    op.drop_index("ix_reference_template_rois_template_id", table_name="reference_template_rois")
    op.drop_table("reference_template_rois")
    op.drop_index("ix_ref_tpl_bank_active", table_name="reference_receipt_templates")
    op.drop_index("ix_reference_receipt_templates_bank_key", table_name="reference_receipt_templates")
    op.drop_table("reference_receipt_templates")
    op.drop_index("ix_bank_pdf_meta_bank_enabled_channel", table_name="bank_pdf_metadata_allowlist")
    op.drop_index("ix_bank_pdf_metadata_allowlist_bank_key", table_name="bank_pdf_metadata_allowlist")
    op.drop_table("bank_pdf_metadata_allowlist")
