"""Coding practice: linked handles, synced stats, daily snapshots, weekly goal

Revision ID: 1b3d5f7a9c2e
Revises: 0a2c4e6f8b1d
Create Date: 2026-12-06 16:49:16.522271
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "1b3d5f7a9c2e"
down_revision: str | None = "0a2c4e6f8b1d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "coding_profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("platform", sa.String(length=20), nullable=False),
        sa.Column("handle", sa.String(length=60), nullable=False),
        sa.Column("verify_code", sa.String(length=40), nullable=False),
        sa.Column("verify_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("max_rating", sa.Integer(), nullable=True),
        sa.Column("rank", sa.String(length=60), nullable=False),
        sa.Column("solved_total", sa.Integer(), nullable=False),
        sa.Column(
            "solved_by",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "tags",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("contests", sa.Integer(), nullable=False),
        sa.Column("last_contest_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "activity",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "solved_ids",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("cursor", sa.Integer(), nullable=False),
        sa.Column("target_rating", sa.Integer(), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sync_error", sa.String(length=300), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_coding_profiles_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_coding_profiles")),
        sa.UniqueConstraint("user_id", "platform", name=op.f("uq_coding_profiles_user_id")),
    )
    op.create_index(
        op.f("ix_coding_profiles_user_id"), "coding_profiles", ["user_id"], unique=False
    )
    op.create_table(
        "coding_snapshots",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("solved_total", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["coding_profiles.id"],
            name=op.f("fk_coding_snapshots_profile_id_coding_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("profile_id", "day", name=op.f("pk_coding_snapshots")),
    )
    op.add_column("user_settings", sa.Column("weekly_solve_goal", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("user_settings", "weekly_solve_goal")
    op.drop_table("coding_snapshots")
    op.drop_index(op.f("ix_coding_profiles_user_id"), table_name="coding_profiles")
    op.drop_table("coding_profiles")
