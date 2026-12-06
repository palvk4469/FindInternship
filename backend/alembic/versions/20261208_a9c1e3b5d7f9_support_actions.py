"""Voluntary support actions: stars, shares, contributions and self-reported tips

Revision ID: a9c1e3b5d7f9
Revises: 1b3d5f7a9c2e
Create Date: 2026-12-08 17:15:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a9c1e3b5d7f9"
down_revision: str | None = "1b3d5f7a9c2e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "support_actions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("supporter_name", sa.String(length=80), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("amount_inr", sa.Integer(), nullable=True),
        sa.Column("milestone", sa.String(length=60), nullable=False),
        sa.Column("note", sa.String(length=280), nullable=False),
        sa.Column("is_public", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_support_actions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_support_actions")),
    )
    op.create_index(op.f("ix_support_actions_kind"), "support_actions", ["kind"], unique=False)
    op.create_index(
        op.f("ix_support_actions_user_id"), "support_actions", ["user_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_support_actions_user_id"), table_name="support_actions")
    op.drop_index(op.f("ix_support_actions_kind"), table_name="support_actions")
    op.drop_table("support_actions")
