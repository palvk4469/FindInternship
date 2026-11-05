"""usage metrics

Revision ID: a1c3e5f7b9d2
Revises: 6586d920c96f
Create Date: 2026-11-05 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a1c3e5f7b9d2"
down_revision: str | None = "6586d920c96f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "matches", sa.Column("feedback", sa.String(length=12), server_default="", nullable=False)
    )


def downgrade() -> None:
    op.drop_column("matches", "feedback")
    op.drop_column("users", "last_seen_at")
