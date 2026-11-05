"""more India company boards

Revision ID: b3d5f7a9c1e4
Revises: a1c3e5f7b9d2
Create Date: 2026-11-05 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b3d5f7a9c1e4"
down_revision: str | None = "a1c3e5f7b9d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# India-based product companies whose public boards exist (found with
# `python -m app.cli discover-boards`, 2026-11-05). Global companies were left out: their
# internships are almost all outside India. Boards already added by an admin are skipped.
BOARDS = [
    ("greenhouse", "glance", "Glance"),
    ("greenhouse", "highradius", "HighRadius"),
    ("greenhouse", "zenoti", "Zenoti"),
    ("greenhouse", "observeai", "Observe.AI"),
    ("lever", "meesho", "Meesho"),
    ("lever", "zeta", "Zeta"),
    ("lever", "mindtickle", "Mindtickle"),
    ("lever", "netomi", "Netomi"),
]


def upgrade() -> None:
    for provider, token, company in BOARDS:
        op.execute(
            sa.text(
                "INSERT INTO company_boards (id, provider, token, company, enabled, job_count, "
                "last_error, created_at, updated_at) "
                "VALUES (gen_random_uuid(), :provider, :token, :company, true, 0, '', now(), now()) "
                "ON CONFLICT (provider, token) DO NOTHING"
            ).bindparams(provider=provider, token=token, company=company)
        )


def downgrade() -> None:
    for provider, token, _ in BOARDS:
        op.execute(
            sa.text("DELETE FROM company_boards WHERE provider = :p AND token = :t").bindparams(
                p=provider, t=token
            )
        )
