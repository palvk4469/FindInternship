"""Hiring signals: funding news and HN "Who is hiring?" posts

Revision ID: f1b3d5e7a9c2
Revises: e9a1c3d5f7b9
Create Date: 2026-12-07 09:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "f1b3d5e7a9c2"
down_revision: str | None = "e9a1c3d5f7b9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "company_signals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company", sa.String(length=200), nullable=False),
        sa.Column("company_norm", sa.String(length=200), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("amount", sa.String(length=60), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "found_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("url"),
    )
    op.create_index(op.f("ix_company_signals_company_norm"), "company_signals", ["company_norm"])
    op.create_index(op.f("ix_company_signals_published_at"), "company_signals", ["published_at"])


def downgrade() -> None:
    op.drop_index(op.f("ix_company_signals_published_at"), table_name="company_signals")
    op.drop_index(op.f("ix_company_signals_company_norm"), table_name="company_signals")
    op.drop_table("company_signals")
