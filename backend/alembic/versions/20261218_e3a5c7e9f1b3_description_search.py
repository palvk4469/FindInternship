"""Word index for searching job descriptions

Revision ID: e3a5c7e9f1b3
Revises: d2f4b6c8e0a1
Create Date: 2026-12-11 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e3a5c7e9f1b3"
down_revision: str | None = "d2f4b6c8e0a1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # A search read every description (6-8 s on a small server). An index on the expression
    # needs no new column and doesn't rewrite the table.
    op.create_index(
        "ix_jobs_description_search",
        "jobs",
        [
            sa.text(
                "to_tsvector('simple'::regconfig, translate(left(description, 10000), '/.', '  '))"
            )
        ],
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index("ix_jobs_description_search", table_name="jobs")
