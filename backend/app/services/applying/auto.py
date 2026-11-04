"""Auto mode: act on strong matches without waiting for the student.

Only matches the AI scored at or above the student's auto-apply score are used. Email
applications are queued to send; everything else becomes a ready-to-go hand-off.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Job, Match, Preferences, User
from app.schemas.preferences import PreferencesData
from app.services.applying.notify import send_handoff
from app.services.applying.service import ApplyError, prepare, schedule, send_check
from app.services.applying.state import transition
from app.workers.queue import enqueue

MAX_HANDOFFS_PER_DAY = 10


async def auto_apply(session: AsyncSession, user: User, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    prefs_row = await session.get(Preferences, user.id)
    prefs = PreferencesData.model_validate(prefs_row.data if prefs_row else {})
    if prefs.mode != "auto_high_confidence" or prefs.paused:
        return 0
    candidates = (
        await session.execute(
            select(Match, Job)
            .join(Job, Job.id == Match.job_id)
            .where(
                Match.user_id == user.id,
                Match.decision == "new",
                Match.method.like("llm:%"),
                Match.score >= prefs.auto_submit_score,
                Job.status == "open",
            )
            .order_by(Match.score.desc())
            .limit(prefs.daily_cap)
        )
    ).all()
    handoffs_today = await session.scalar(
        select(func.count()).where(
            Application.user_id == user.id, Application.channel == "handoff",
            Application.auto.is_(True), Application.created_at > now - timedelta(days=1),
        )
    ) or 0  # fmt: skip
    created = 0
    for match, job in candidates:
        if job.apply_kind != "email" and handoffs_today >= MAX_HANDOFFS_PER_DAY:
            continue
        try:
            app = await prepare(session, user, match, auto=True)
        except ApplyError:
            await session.rollback()
            continue
        if app.channel == "email" and "free_email_recruiter" in job.flags:
            pass  # a personal address: left as "ready" so the student looks at it first
        elif app.channel == "email":
            check = await send_check(session, app, now)
            if check.ok:
                await schedule(session, app, now)
                transition(session, app, "queued", note="Auto mode: strong match.")
            elif check.code != "daily_cap":
                app.action_reason = check.message
                transition(session, app, "needs_action", note=check.message)
            else:
                await session.rollback()
                break
        elif app.channel == "handoff":
            handoffs_today += 1
            await send_handoff(session, user, app, job)
        await session.commit()
        if app.channel == "form":
            await enqueue("analyze_application", str(app.id))
        created += 1
    return created
