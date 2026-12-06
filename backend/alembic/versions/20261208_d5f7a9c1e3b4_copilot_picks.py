"""Daily picks on Telegram

Revision ID: d5f7a9c1e3b4
Revises: c4e6a8b0d2f3
Create Date: 2026-12-08 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d5f7a9c1e3b4"
down_revision: str | None = "c4e6a8b0d2f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("user_settings", sa.Column("picks_enabled", sa.Boolean(),
                                             server_default=sa.true(), nullable=False))  # fmt: skip
    op.add_column("user_settings", sa.Column("picks_hour", sa.Integer(), server_default="9",
                                             nullable=False))  # fmt: skip
    op.alter_column("user_settings", "picks_enabled", server_default=None)
    op.alter_column("user_settings", "picks_hour", server_default=None)
    op.add_column("user_settings", sa.Column("last_picks_at", sa.DateTime(timezone=True)))
    op.add_column("matches", sa.Column("picked_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("matches", "picked_at")
    for name in ("last_picks_at", "picks_hour", "picks_enabled"):
        op.drop_column("user_settings", name)
