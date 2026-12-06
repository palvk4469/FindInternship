"""SmartRecruiters and Recruitee boards, more company boards, board suggestions

Revision ID: d7f9b1c3e5a7
Revises: c5e7a9b1d3f5
Create Date: 2026-12-06 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d7f9b1c3e5a7"
down_revision: str | None = "c5e7a9b1d3f5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Public boards checked with `python -m app.cli discover-boards` on 2026-12-06, each listing
# jobs in India at the time. Boards already added by an admin are skipped.
BOARDS = [
    ("greenhouse", "mongodb", "MongoDB"),
    ("greenhouse", "okta", "Okta"),
    ("greenhouse", "zscaler", "Zscaler"),
    ("greenhouse", "gitlab", "GitLab"),
    ("greenhouse", "twilio", "Twilio"),
    ("greenhouse", "elastic", "Elastic"),
    ("greenhouse", "towerresearchcapital", "Tower Research Capital"),
    ("greenhouse", "coinbase", "Coinbase"),
    ("greenhouse", "airbnb", "Airbnb"),
    ("lever", "paytm", "Paytm"),
    ("lever", "pocketfm", "Pocket FM"),
    ("ashby", "openai", "OpenAI"),
    ("ashby", "composio", "Composio"),
    ("smartrecruiters", "Freshworks", "Freshworks"),
    ("smartrecruiters", "Experian", "Experian"),
    ("smartrecruiters", "BoschGroup", "Bosch"),
]


def upgrade() -> None:
    op.create_table(
        "board_suggestions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("company", sa.String(length=200), nullable=False),
        sa.Column("company_norm", sa.String(length=200), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),  # fmt: skip
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_board_suggestions_company_norm"), "board_suggestions", ["company_norm"]
    )
    op.create_index(op.f("ix_board_suggestions_user_id"), "board_suggestions", ["user_id"])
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
    op.drop_index(op.f("ix_board_suggestions_user_id"), table_name="board_suggestions")
    op.drop_index(op.f("ix_board_suggestions_company_norm"), table_name="board_suggestions")
    op.drop_table("board_suggestions")
