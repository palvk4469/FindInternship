"""program reminders and company opening history

Revision ID: e9a1c3d5f7b9
Revises: d7f9b1c3e5a7
Create Date: 2026-12-06 21:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e9a1c3d5f7b9"
down_revision: str | None = "d7f9b1c3e5a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "program_reminders",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("program_id", sa.String(length=60), nullable=False),
        sa.Column("last_sent", sa.String(length=7), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),  # fmt: skip
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "program_id"),
    )
    op.create_table(
        "company_openings",
        sa.Column("company_norm", sa.String(length=300), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("company", sa.String(length=300), nullable=False),
        sa.Column("internships", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("company_norm", "month"),
    )
    # Start the history from the internships already stored.
    op.execute(
        "INSERT INTO company_openings (company_norm, month, company, internships) "
        "SELECT company_norm, date_trunc('month', coalesce(posted_at, first_seen))::date, "
        "min(company), count(*) FROM jobs "
        "WHERE job_type = 'internship' AND duplicate_of IS NULL AND company_norm <> '' "
        "GROUP BY 1, 2"
    )


def downgrade() -> None:
    op.drop_table("company_openings")
    op.drop_table("program_reminders")
