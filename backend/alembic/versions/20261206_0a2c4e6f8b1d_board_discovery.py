"""Board discovery: found boards and their job counts on suggestions

Revision ID: 0a2c4e6f8b1d
Revises: f7b9c1d3e5a6
Create Date: 2026-12-06 16:27:59.476740
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0a2c4e6f8b1d"
down_revision: str | None = "f7b9c1d3e5a6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


NEW = {
    "origin": (sa.String(length=20), "student"),
    "provider": (sa.String(length=40), ""),
    "token": (sa.String(length=100), ""),
    "job_count": (sa.Integer(), "0"),
    "india_count": (sa.Integer(), "0"),
    "student_count": (sa.Integer(), "0"),
    "check_error": (sa.String(length=300), ""),
}


def upgrade() -> None:
    # Existing suggestions get the defaults; the app sets values from then on.
    for name, (type_, default) in NEW.items():
        op.add_column(
            "board_suggestions",
            sa.Column(name, type_, nullable=False, server_default=default),
        )
        op.alter_column("board_suggestions", name, server_default=None)
    op.add_column(
        "board_suggestions", sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.alter_column("board_suggestions", "user_id", existing_type=sa.UUID(), nullable=True)
    op.create_index(
        "uq_board_suggestions_discovered",
        "board_suggestions",
        ["provider", "token"],
        unique=True,
        postgresql_where=sa.text("origin = 'discovered'"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_board_suggestions_discovered",
        table_name="board_suggestions",
        postgresql_where=sa.text("origin = 'discovered'"),
    )
    op.execute("DELETE FROM board_suggestions WHERE user_id IS NULL")  # found by FindIntern
    op.alter_column("board_suggestions", "user_id", existing_type=sa.UUID(), nullable=False)
    op.drop_column("board_suggestions", "check_error")
    op.drop_column("board_suggestions", "checked_at")
    op.drop_column("board_suggestions", "student_count")
    op.drop_column("board_suggestions", "india_count")
    op.drop_column("board_suggestions", "job_count")
    op.drop_column("board_suggestions", "token")
    op.drop_column("board_suggestions", "provider")
    op.drop_column("board_suggestions", "origin")
