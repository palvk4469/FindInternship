"""More company boards hiring in India, on providers FindIntern can submit to

Revision ID: f7b9d1e3a5c4
Revises: e6a8c0d2f4b3
Create Date: 2026-12-08 16:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f7b9d1e3a5c4"
down_revision: str | None = "e6a8c0d2f4b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Public Greenhouse, Lever and Ashby boards checked with `python -m app.cli discover-boards` on
# 2026-12-08, each listing open roles in India at the time. Applications to these go through
# FindIntern's own form filler instead of being handed back to the student. Boards already
# tracked are skipped.
BOARDS = [
    ("ashby", "bureau", "Bureau"),
    ("ashby", "signoz", "SigNoz"),
    ("ashby", "plane", "Plane"),
    ("ashby", "spotdraft", "SpotDraft"),
    ("ashby", "headout", "Headout"),
    ("ashby", "level-ai", "Level AI"),
    ("lever", "100ms", "100ms"),
    ("lever", "gushwork", "Gushwork"),
    ("greenhouse", "truefoundry", "TrueFoundry"),
    ("greenhouse", "freshprints", "Fresh Prints"),
    ("greenhouse", "harnessinc", "Harness"),
    ("greenhouse", "fivetran", "Fivetran"),
    ("greenhouse", "gleanwork", "Glean"),
    ("greenhouse", "purestorage", "Pure Storage"),
    ("greenhouse", "chargepoint", "ChargePoint"),
    ("greenhouse", "squarepointcapital", "Squarepoint Capital"),
    ("greenhouse", "quberesearchandtechnologies", "Qube Research & Technologies"),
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
