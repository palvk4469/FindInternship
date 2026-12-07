"""Pause Careerlift: its terms of use don't allow reusing its listings

Revision ID: c4e6a8b0d2f1
Revises: b1d3f5a7c9e2
Create Date: 2026-12-10 08:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c4e6a8b0d2f1"
down_revision: str | None = "b1d3f5a7c9e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "INSERT INTO source_state (name, enabled, consecutive_failures, last_error) "
        "VALUES ('careerlift', false, 0, '') "
        "ON CONFLICT (name) DO UPDATE SET enabled = false"
    )
    # The same opening on another site, merged under a Careerlift listing, takes its place: the
    # oldest open duplicate becomes the root and the others point at it.
    op.execute(
        """
        WITH ranked AS (
            SELECT d.id, d.duplicate_of AS old_root,
                   first_value(d.id) OVER (PARTITION BY d.duplicate_of ORDER BY d.first_seen, d.id)
                       AS new_root
            FROM jobs d JOIN jobs r ON r.id = d.duplicate_of
            WHERE r.source = 'careerlift' AND d.status = 'open'
        )
        UPDATE jobs SET duplicate_of = CASE WHEN ranked.id = ranked.new_root THEN NULL
                                            ELSE ranked.new_root END
        FROM ranked WHERE jobs.id = ranked.id
        """
    )
    # Its listings stop showing; students' saved and applied jobs keep their rows.
    op.execute("UPDATE jobs SET status = 'closed' WHERE source = 'careerlift' AND status = 'open'")


def downgrade() -> None:
    # Listings come back on the next run once an admin turns the source on again.
    op.execute("UPDATE source_state SET enabled = true WHERE name = 'careerlift'")
