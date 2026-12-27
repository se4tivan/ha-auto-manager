"""vehicle recommended fuel type

Revision ID: a7c3d9e2f4b1
Revises: be4f37eb1ba8
Create Date: 2026-12-22 13:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7c3d9e2f4b1"
down_revision: str | None = "be4f37eb1ba8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("vehicles", sa.Column("fuel_type", sa.String(length=32), nullable=True))


def downgrade() -> None:
    op.drop_column("vehicles", "fuel_type")
