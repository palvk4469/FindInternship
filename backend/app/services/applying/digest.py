"""Daily summary email, sent around 8 am in the student's timezone."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Job, Match, Preferences, Profile, User, UserSettings
from app.schemas.preferences import PreferencesData
from app.services.applying.notify import action_link
from app.services.mail import OutgoingEmail, render, send_email
from app.services.matching.visibility import visible_clause
from app.services.programs import opening_soon as opening_programs

DIGEST_HOUR = 8


def _local_now(tz: str, now: datetime) -> datetime:
    try:
        return now.astimezone(ZoneInfo(tz))
    except ZoneInfoNotFoundError:
        return now.astimezone(ZoneInfo("Asia/Kolkata"))


def is_due(settings: UserSettings, now: datetime) -> bool:
    if not settings.digest_enabled:
        return False
    local = _local_now(settings.timezone, now)
    if local.hour < DIGEST_HOUR:
        return False
    if settings.last_digest_at is None:
        return True
    return _local_now(settings.timezone, settings.last_digest_at).date() < local.date()


async def build_and_send(session: AsyncSession, user: User, now: datetime) -> bool:
    """Send the digest if there's anything worth saying. Returns True if sent."""
    settings = await session.get(UserSettings, user.id)
    if settings is None:
        return False
    since = settings.last_digest_at or now - timedelta(days=1)
    prefs_row = await session.get(Preferences, user.id)
    prefs = PreferencesData.model_validate(prefs_row.data if prefs_row else {})
    profile = await session.get(Profile, user.id)

    matches = (
        await session.execute(
            select(Match, Job).join(Job, Job.id == Match.job_id)
            .where(Match.user_id == user.id, Match.decision == "new", Job.status == "open",
                   visible_clause(prefs.score_threshold), Match.created_at > since)
            .order_by(Match.score.desc()).limit(5)
        )
    ).all()  # fmt: skip
    apps = (
        await session.execute(
            select(Application, Job).join(Job, Job.id == Application.job_id)
            .where(Application.user_id == user.id)
        )
    ).all()  # fmt: skip
    # Ones the student finishes on another site get one-tap links: a lazy "I applied" tap is
    # the only way FindIntern learns about them.
    actions = [
        {"role": j.role, "company": j.company, "reason": a.action_reason,
         "applied_link": action_link(a, "applied") if a.channel == "handoff" else "",
         "skip_link": action_link(a, "skip") if a.channel == "handoff" else ""}
        for a, j in apps if a.status == "needs_action"
    ]  # fmt: skip
    sent = [{"role": j.role, "company": j.company} for a, j in apps
            if a.status == "submitted" and a.submitted_at and a.submitted_at > since]  # fmt: skip
    failed = [{"role": j.role, "company": j.company, "error": a.error} for a, j in apps
              if a.status == "failed" and a.updated_at > since]  # fmt: skip
    match_items = [
        {"score": m.score, "role": j.role, "company": j.company, "pay": j.stipend_text}
        for m, j in matches
    ]
    programs = [
        {"name": p.name, "url": str(p.url)} for p in opening_programs(now.date())
    ]  # only ever an extra line: it never causes an email on its own
    settings.last_digest_at = now
    if not (actions or sent or failed or match_items):
        await session.commit()
        return False
    name = profile.full_name.split()[0] if profile and profile.full_name else "there"
    text, html = render("digest", name=name, actions=actions, matches=match_items, sent=sent,
                        failed=failed, programs=programs)  # fmt: skip
    parts = []
    if actions:
        parts.append(f"{len(actions)} waiting for you")
    if match_items:
        parts.append(f"{len(match_items)} new match{'es' if len(match_items) > 1 else ''}")
    if sent:
        parts.append(f"{len(sent)} sent")
    await send_email(
        session,
        OutgoingEmail(to=user.email, subject=f"FindIntern: {', '.join(parts) or 'update'}",
                      text=text, html=html),
        kind="digest", user_id=user.id,
    )  # fmt: skip
    await session.commit()
    return True


async def send_due_digests(session: AsyncSession, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    rows = (
        await session.execute(
            select(User, UserSettings).join(UserSettings, UserSettings.user_id == User.id)
            .where(User.is_active, User.verified_at.is_not(None))
        )
    ).all()  # fmt: skip
    sent = 0
    for user, settings in rows:
        if is_due(settings, now) and await build_and_send(session, user, now):
            sent += 1
    return sent
