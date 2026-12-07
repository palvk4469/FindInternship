"""What came of an application (interview, offer, accepted, rejected), reported by the student

Revision ID: d5f7b9c1e3a2
Revises: c4e6a8b0d2f1
Create Date: 2026-12-11 08:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d5f7b9c1e3a2"
down_revision: str | None = "c4e6a8b0d2f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "applications",
        sa.Column("result", sa.String(length=20), server_default="", nullable=False),
    )
    op.add_column("applications", sa.Column("result_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(op.f("ix_applications_result"), "applications", ["result"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_applications_result"), table_name="applications")
    op.drop_column("applications", "result_at")
    op.drop_column("applications", "result")
