"""Instant alerts: tell a student about new jobs soon after FindIntern finds them.

A job is worth an alert when it was found recently and it is from a company the student
follows, fits one of their saved searches, or is a match good enough to show on Matches. Each
job is sent at most once (`alert_log`), several jobs go in one message, and messages are spaced
out and capped per day so alerts never turn into noise.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import AlertLog, Job, Match, Preferences, Profile, User, UserSettings, Watch
from app.schemas.preferences import PreferencesData
from app.services import telegram
from app.services.mail import OutgoingEmail, render, send_email
from app.services.matching.visibility import visible_clause
from app.services.watches import describe, matches_watch

WINDOW = timedelta(hours=24)  # only jobs first seen this recently are "new"
ALERT_GAP = timedelta(minutes=30)
MAX_PER_DAY = 6
MAX_ITEMS = 10


@dataclass
class AlertItem:
    job: Job
    reason: str
    followed: bool  # from a followed company or saved search (shown first)
    score: int = 0


async def collect(session: AsyncSession, user: User, now: datetime) -> list[AlertItem]:
    """New jobs this student hasn't been alerted about yet, best first."""
    already = select(AlertLog.job_id).where(AlertLog.user_id == user.id)
    fresh = (
        Job.status == "open",
        Job.duplicate_of.is_(None),
        Job.first_seen > now - WINDOW,
        Job.id.not_in(already),
    )
    items: dict[uuid.UUID, AlertItem] = {}

    watches = list(await session.scalars(select(Watch).where(Watch.user_id == user.id)))
    if watches:
        earliest = min(w.created_at for w in watches)
        for job in await session.scalars(select(Job).where(*fresh, Job.first_seen > earliest)):
            for watch in watches:
                # Jobs that were already listed when the student followed aren't news.
                if job.first_seen > watch.created_at and matches_watch(watch, job):
                    reason = (
                        f"You follow {watch.company}"
                        if watch.company and not watch.query and not watch.filters
                        else f"Saved search: {describe(watch)}"
                    )
                    items[job.id] = AlertItem(job, reason, followed=True)
                    break

    prefs_row = await session.get(Preferences, user.id)
    prefs = PreferencesData.model_validate(prefs_row.data if prefs_row else {})
    rows = await session.execute(
        select(Match, Job).join(Job, Job.id == Match.job_id)
        .where(*fresh, Match.user_id == user.id, Match.decision == "new",
               visible_clause(prefs.score_threshold))
    )  # fmt: skip
    for match, job in rows:
        if job.id in items:
            items[job.id].score = match.score
        else:
            items[job.id] = AlertItem(
                job, f"{match.score}% match", followed=False, score=match.score
            )

    return sorted(
        items.values(), key=lambda i: (not i.followed, -i.score, -i.job.first_seen.timestamp())
    )


def pay_text(job: Job) -> str:
    if job.stipend_text:
        return job.stipend_text
    if job.stipend_min:
        return f"₹{job.stipend_min:,}/month"
    return ""


def _line(item: AlertItem) -> dict[str, str]:
    job = item.job
    where = "Remote" if job.workplace == "remote" else job.location
    details = " · ".join(p for p in (where, pay_text(job)) if p)
    return {"role": job.role, "company": job.company, "details": details,
            "reason": item.reason, "url": job.url}  # fmt: skip


def _subject(items: list[AlertItem]) -> str:
    if len(items) == 1:
        return f"New: {items[0].job.role} at {items[0].job.company}"[:300]
    companies = list(dict.fromkeys(i.job.company for i in items))
    names = ", ".join(companies[:3]) + (" and more" if len(companies) > 3 else "")
    return f"{len(items)} new jobs for you: {names}"[:300]


def _telegram_text(lines: list[dict[str, str]], more: int, link: str) -> str:
    out = [f"New on FindIntern ({len(lines) + more})", ""]
    for line in lines:
        out.append(f"• {line['role']} at {line['company']}")
        if line["details"]:
            out.append(f"  {line['details']}")
        out.append(f"  {line['reason']}")
        out.append(f"  {line['url']}")
        out.append("")
    if more:
        out.append(f"…and {more} more.")
    out.append(f"Open FindIntern: {link}")
    return "\n".join(out)


async def sent_today(session: AsyncSession, user_id: uuid.UUID, now: datetime) -> int:
    count = await session.scalar(
        select(func.count(func.distinct(AlertLog.sent_at))).where(
            AlertLog.user_id == user_id, AlertLog.sent_at > now - timedelta(days=1)
        )
    )
    return int(count or 0)


async def send_alerts(session: AsyncSession, user: User, now: datetime | None = None) -> int:
    """Send one grouped alert if there's anything new. Returns how many jobs it covered."""
    now = now or datetime.now(UTC)
    settings = await session.get(UserSettings, user.id)
    if settings is None or not settings.alerts_enabled or user.verified_at is None:
        return 0
    use_telegram = bool(settings.telegram_chat_id) and telegram.enabled()
    if not (settings.alerts_email or use_telegram):
        return 0
    if settings.last_alert_at and now - settings.last_alert_at < ALERT_GAP:
        return 0  # the jobs wait for the next message
    if await sent_today(session, user.id, now) >= MAX_PER_DAY:
        return 0
    items = await collect(session, user, now)
    if not items:
        return 0

    shown, more = items[:MAX_ITEMS], max(len(items) - MAX_ITEMS, 0)
    lines = [_line(i) for i in shown]
    link = f"{get_settings().app_url}/jobs?new=1"
    if settings.alerts_email:
        profile = await session.get(Profile, user.id)
        name = profile.full_name.split()[0] if profile and profile.full_name else "there"
        text, html = render("new_jobs", name=name, items=lines, more=more, link=link)
        await send_email(
            session,
            OutgoingEmail(to=user.email, subject=_subject(items), text=text, html=html),
            kind="alert", user_id=user.id,
        )  # fmt: skip
    if use_telegram:
        await telegram.send_message(settings.telegram_chat_id, _telegram_text(lines, more, link))

    # Everything collected counts as sent, including the "…and N more", so nothing trickles in
    # again one job at a time.
    for item in items:
        session.add(AlertLog(user_id=user.id, job_id=item.job.id, sent_at=now))
    settings.last_alert_at = now
    await session.commit()
    return len(items)
