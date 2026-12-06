"""Follow-ups in the same thread and reply tracking

Revision ID: c4e6a8b0d2f3
Revises: b3d5f7a9c1e2
Create Date: 2026-12-07 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "c4e6a8b0d2f3"
down_revision: str | None = "b3d5f7a9c1e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OUTREACH = [
    ("thread_refs", postgresql.JSONB(astext_type=sa.Text()), sa.text("'[]'::jsonb")),
    ("followup_status", sa.String(length=20), ""),
    ("followup_body", sa.Text(), ""),
    ("auto_followup", sa.Boolean(), sa.false()),
]
SETTINGS = [
    ("imap_enabled", sa.Boolean(), sa.false()),
    ("imap_host", sa.String(length=255), ""),
    ("imap_port", sa.Integer(), "993"),
    ("imap_error", sa.String(length=500), ""),
]


def upgrade() -> None:
    for table, columns in (("outreach", OUTREACH), ("user_settings", SETTINGS)):
        for name, type_, default in columns:
            op.add_column(table, sa.Column(name, type_, server_default=default, nullable=False))
            op.alter_column(table, name, server_default=None)
    op.add_column(
        "outreach", sa.Column("followup_scheduled_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "user_settings", sa.Column("imap_checked_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "applications", sa.Column("replied_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "applications",
        sa.Column("reply_kind", sa.String(length=20), server_default="", nullable=False),
    )
    op.alter_column("applications", "reply_kind", server_default=None)


def downgrade() -> None:
    op.drop_column("applications", "reply_kind")
    op.drop_column("applications", "replied_at")
    op.drop_column("user_settings", "imap_checked_at")
    op.drop_column("outreach", "followup_scheduled_at")
    for table, columns in (("user_settings", SETTINGS), ("outreach", OUTREACH)):
        for name, _, _ in reversed(columns):
            op.drop_column(table, name)
