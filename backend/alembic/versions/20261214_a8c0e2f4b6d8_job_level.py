"""jobs.level: intern, entry, mid or senior, for fresher job filters

Revision ID: a8c0e2f4b6d8
Revises: f7b9d1e3a5c4
Create Date: 2026-12-08 18:00:00.000000

Adds the column only: filling it for stored jobs is `python -m app.cli backfill-jobs`, run
after deploy, so the API isn't held up at start.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a8c0e2f4b6d8"
down_revision: str | None = "f7b9d1e3a5c4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "jobs", sa.Column("level", sa.String(length=10), nullable=False, server_default="")
    )
    op.create_index(op.f("ix_jobs_level"), "jobs", ["level"])


def downgrade() -> None:
    op.drop_index(op.f("ix_jobs_level"), table_name="jobs")
    op.drop_column("jobs", "level")
