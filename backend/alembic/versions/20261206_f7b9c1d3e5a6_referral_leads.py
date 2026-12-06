"""Referral leads pasted from posts or started from a job

Revision ID: f7b9c1d3e5a6
Revises: e6a8b0d2f4c5
Create Date: 2026-12-06 16:17:04.250660
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "f7b9c1d3e5a6"
down_revision: str | None = "e6a8b0d2f4c5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "referral_leads",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("company", sa.String(length=200), nullable=False),
        sa.Column("company_norm", sa.String(length=200), nullable=False),
        sa.Column("role", sa.String(length=200), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("post_url", sa.String(length=500), nullable=False),
        sa.Column("post_text", sa.Text(), nullable=False),
        sa.Column("poster_name", sa.String(length=200), nullable=False),
        sa.Column("poster_headline", sa.String(length=300), nullable=False),
        sa.Column("contact_email", sa.String(length=320), nullable=False),
        sa.Column("apply_url", sa.String(length=1000), nullable=False),
        sa.Column("deadline", sa.String(length=60), nullable=False),
        sa.Column("note", sa.String(length=400), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("method", sa.String(length=40), nullable=False),
        sa.Column(
            "evidence",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("follow_up_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False),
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
            ["job_id"], ["jobs.id"], name=op.f("fk_referral_leads_job_id_jobs"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_referral_leads_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_referral_leads")),
    )
    op.create_index(
        "ix_referral_leads_user_company",
        "referral_leads",
        ["user_id", "company_norm"],
        unique=False,
    )
    op.create_index(
        "ix_referral_leads_user_status", "referral_leads", ["user_id", "status"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_referral_leads_user_status", table_name="referral_leads")
    op.drop_index("ix_referral_leads_user_company", table_name="referral_leads")
    op.drop_table("referral_leads")
