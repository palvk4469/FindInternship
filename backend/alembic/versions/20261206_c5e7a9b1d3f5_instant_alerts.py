"""instant alerts: followed companies, saved searches, alert log, Telegram

Revision ID: c5e7a9b1d3f5
Revises: b3d5f7a9c1e4
Create Date: 2026-12-06 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "c5e7a9b1d3f5"
down_revision: str | None = "b3d5f7a9c1e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "watches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("company", sa.String(length=300), nullable=False),
        sa.Column("company_norm", sa.String(length=300), nullable=False),
        sa.Column("query", sa.String(length=200), nullable=False),
        sa.Column(
            "filters",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),  # fmt: skip
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_watches_user_id"), "watches", ["user_id"], unique=False)
    op.create_table(
        "alert_log",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "job_id"),
    )
    op.create_index(op.f("ix_alert_log_sent_at"), "alert_log", ["sent_at"], unique=False)

    true, empty = sa.text("true"), sa.text("''")
    op.add_column(
        "user_settings",
        sa.Column("alerts_enabled", sa.Boolean(), server_default=true, nullable=False),
    )
    op.add_column(
        "user_settings",
        sa.Column("alerts_email", sa.Boolean(), server_default=true, nullable=False),
    )
    op.add_column(
        "user_settings", sa.Column("last_alert_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "user_settings",
        sa.Column("telegram_chat_id", sa.String(length=40), server_default=empty, nullable=False),
    )
    op.add_column(
        "user_settings",
        sa.Column("telegram_link_hash", sa.String(length=64), server_default=empty, nullable=False),
    )
    op.add_column(
        "user_settings",
        sa.Column("telegram_link_expires", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "user_settings", sa.Column("jobs_seen_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    for column in (
        "jobs_seen_at", "telegram_link_expires", "telegram_link_hash", "telegram_chat_id",
        "last_alert_at", "alerts_email", "alerts_enabled",
    ):  # fmt: skip
        op.drop_column("user_settings", column)
    op.drop_index(op.f("ix_alert_log_sent_at"), table_name="alert_log")
    op.drop_table("alert_log")
    op.drop_index(op.f("ix_watches_user_id"), table_name="watches")
    op.drop_table("watches")
