"""Find C++, C# and .NET through the description word index

Revision ID: f4b6d8f0a2c4
Revises: e3a5c7e9f1b3
Create Date: 2026-12-11 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f4b6d8f0a2c4"
down_revision: str | None = "e3a5c7e9f1b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW = (
    "to_tsvector('simple'::regconfig, translate(replace(replace(replace("
    "lower(left(description, 10000)), 'c++', ' cplusplus'), 'c#', ' csharp'), "
    "'.net', ' dotnet'), '/.', '  '))"
)
OLD = "to_tsvector('simple'::regconfig, translate(left(description, 10000), '/.', '  '))"


def _rebuild(expression: str) -> None:
    op.drop_index("ix_jobs_description_search", table_name="jobs")
    op.create_index(
        "ix_jobs_description_search", "jobs", [sa.text(expression)], postgresql_using="gin"
    )


def upgrade() -> None:
    # "C++" and "C#" had no word the index could look up, so those searches read every
    # description (about 20 s). Spelled as words in the index, they use it like any other.
    _rebuild(NEW)


def downgrade() -> None:
    _rebuild(OLD)
