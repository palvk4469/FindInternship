"""seed company boards

Revision ID: e4a9d8216c45
Revises: c4b872208d2e
Create Date: 2026-11-03 18:53:54.297331
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e4a9d8216c45"
down_revision: str | None = "c4b872208d2e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Public boards verified to exist and to list roles relevant to students in India
# (checked 2026-11-03). Admins can add or disable boards in the app.
BOARDS = [
    ("greenhouse", "razorpaysoftwareprivatelimited", "Razorpay"),
    ("greenhouse", "groww", "Groww"),
    ("greenhouse", "hackerrank", "HackerRank"),
    ("greenhouse", "inmobi", "InMobi"),
    ("greenhouse", "druva", "Druva"),
    ("greenhouse", "rubrik", "Rubrik"),
    ("greenhouse", "databricks", "Databricks"),
    ("greenhouse", "stripe", "Stripe"),
    ("greenhouse", "cloudflare", "Cloudflare"),
    ("lever", "cred", "CRED"),
    ("lever", "fampay", "FamPay"),
    ("ashby", "Certa", "Certa"),
    ("ashby", "sarvam", "Sarvam AI"),
    ("ashby", "atlan", "Atlan"),
    ("ashby", "notion", "Notion"),
    ("ashby", "ramp", "Ramp"),
    ("ashby", "linear", "Linear"),
]

_boards = sa.table(
    "company_boards",
    sa.column("id", sa.Uuid()),
    sa.column("provider", sa.String()),
    sa.column("token", sa.String()),
    sa.column("company", sa.String()),
    sa.column("enabled", sa.Boolean()),
    sa.column("job_count", sa.Integer()),
    sa.column("last_error", sa.String()),
)


def upgrade() -> None:
    op.bulk_insert(
        _boards,
        [
            {"id": uuid.uuid4(), "provider": p, "token": t, "company": c, "enabled": True,
             "job_count": 0, "last_error": ""}
            for p, t, c in BOARDS
        ],
    )  # fmt: skip


def downgrade() -> None:
    for provider, token, _ in BOARDS:
        op.execute(_boards.delete().where(_boards.c.provider == provider, _boards.c.token == token))
