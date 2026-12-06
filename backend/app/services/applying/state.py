"""Application status changes. Every change is recorded as an event (the timeline)."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, ApplicationEvent

ALLOWED: dict[str, set[str]] = {
    "": {"preparing", "ready", "queued", "needs_action", "skipped"},
    "preparing": {"ready", "needs_action", "skipped", "preparing"},
    "ready": {"queued", "skipped", "needs_action"},
    "queued": {"submitting", "skipped", "needs_action", "ready"},
    "submitting": {"submitted", "failed", "queued", "needs_action"},
    "needs_action": {"submitted", "skipped", "queued", "ready", "preparing", "needs_action"},
    "failed": {"queued", "needs_action", "skipped", "ready", "preparing"},
    "skipped": {"ready", "needs_action"},
    "submitted": {"withdrawn", "replied"},
    "replied": {"withdrawn"},
    "withdrawn": set(),
}


class InvalidTransition(Exception):
    pass


def transition(
    session: AsyncSession,
    app: Application,
    to: str,
    *,
    actor: str = "system",
    note: str = "",
    data: dict[str, Any] | None = None,
) -> None:
    current = app.status or ""
    if to not in ALLOWED[current]:
        raise InvalidTransition(f"Can't go from {current or 'new'} to {to}")
    app.status = to
    if to == "submitted" and app.submitted_at is None:
        app.submitted_at = datetime.now(UTC)
    if to != "needs_action":
        app.action_reason = ""
    session.add(
        ApplicationEvent(
            application_id=app.id, from_status=current, to_status=to, actor=actor,
            note=note[:1000], data=data or {}, at=datetime.now(UTC),
        )
    )  # fmt: skip
