"""Experience: years a job asks for, and current CTC and notice period for people working now

Revision ID: c1e3a5b7d9f2
Revises: b9d1f3a5c7e9
Create Date: 2026-12-08 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c1e3a5b7d9f2"
down_revision: str | None = "b9d1f3a5c7e9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Nullable without a default, so this is instant; `app.cli backfill-jobs` fills it in.
    op.add_column("jobs", sa.Column("min_years", sa.Integer(), nullable=True))
    op.create_index("ix_jobs_min_years", "jobs", ["min_years"])
    for column in ("current_ctc", "expected_ctc", "notice_period_days"):
        op.add_column("profiles", sa.Column(column, sa.Integer(), nullable=True))


def downgrade() -> None:
    for column in ("notice_period_days", "expected_ctc", "current_ctc"):
        op.drop_column("profiles", column)
    op.drop_index("ix_jobs_min_years", table_name="jobs")
    op.drop_column("jobs", "min_years")
