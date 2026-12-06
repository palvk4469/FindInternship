"""Platform user reviews and helpful votes

Revision ID: e6a8b0d2f4c5
Revises: d5f7a9c1e3b4
Create Date: 2026-12-08 15:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e6a8b0d2f4c5"
down_revision: str | None = "d5f7a9c1e3b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "platform_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("author_name", sa.String(length=80), nullable=False),
        sa.Column("author_role", sa.String(length=100), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("helpful", sa.Boolean(), nullable=False),
        sa.Column("feature_area", sa.String(length=32), nullable=False),
        sa.Column("outcome_tag", sa.String(length=60), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("helpful_votes", sa.Integer(), nullable=False),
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
        sa.CheckConstraint(
            "rating >= 1 AND rating <= 5", name=op.f("ck_platform_reviews_rating_range")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_platform_reviews_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_platform_reviews")),
    )
    op.create_index(
        op.f("ix_platform_reviews_feature_area"),
        "platform_reviews",
        ["feature_area"],
        unique=False,
    )
    op.create_index(
        op.f("ix_platform_reviews_user_id"),
        "platform_reviews",
        ["user_id"],
        unique=True,
    )

    op.create_table(
        "review_helpful_votes",
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["platform_reviews.id"],
            name=op.f("fk_review_helpful_votes_review_id_platform_reviews"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_review_helpful_votes_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("review_id", "user_id", name=op.f("pk_review_helpful_votes")),
    )


def downgrade() -> None:
    op.drop_table("review_helpful_votes")
    op.drop_index(op.f("ix_platform_reviews_user_id"), table_name="platform_reviews")
    op.drop_index(op.f("ix_platform_reviews_feature_area"), table_name="platform_reviews")
    op.drop_table("platform_reviews")
