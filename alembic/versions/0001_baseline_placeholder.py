"""Baseline: пустая ревизия для привязки истории миграций.

На существующей БД, созданной через init_schema/create_all:
  alembic stamp 0001_baseline

Далее новые изменения — через alembic revision --autogenerate.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-05-11

"""
from typing import Sequence, Union

# revision identifiers, used by Alembic.
revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
