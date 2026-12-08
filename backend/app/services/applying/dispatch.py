"""Send queued email applications, safely.

The order matters: the status is committed as `submitting` *before* the email is handed to
SMTP. If the process dies mid-send we can't know whether the recruiter got it, so such rows
become "please verify" (`needs_action`) and are never re-sent automatically.
"""

import logging
from datetime import UTC, datetime, timedelta

import aiosmtplib
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, ApplicationEvent, Job, Profile, UserSettings
from app.services.applying.notify import send_attention
from app.services.applying.service import send_check
from app.services.applying.state import transition
from app.services.mail import OutgoingEmail, send_email
from app.services.mail.sender import Attachment, explain_smtp_error, personal_smtp
from app.storage import resolve
from app.workers.queue import enqueue

log = logging.getLogger(__name__)

STUCK_AFTER = timedelta(minutes=10)
# A form read or draft waits for the one heavy slot, which a harvest can hold for 20+ minutes
# (heavy jobs retry for up to 30). Give up only after that.
PREPARING_STUCK_AFTER = timedelta(minutes=35)
# A worker restart (a deploy) loses the read or draft it was doing. That isn't the student's
# doing, so it is tried again this many times before they are asked.
PREPARE_RETRIES = 2
RETRY_DELAY = timedelta(minutes=15)
MAX_ATTEMPTS = 3
_HOLD = {"paused", "daily_cap", "source_cap"}  # temporary: try again later


async def recover_stuck(session: AsyncSession, now: datetime) -> int:
    rows = list(
        await session.scalars(
            select(Application).where(
                Application.status == "submitting", Application.updated_at < now - STUCK_AFTER
            )
        )
    )
    for app in rows:
        app.action_reason = (
            "We couldn't confirm whether this email was sent. Check your Sent folder, then "
            "mark it as applied or send it again."
            if app.channel == "email"
            else "We couldn't confirm whether this form was submitted. Check your email or the "
            "company's site, then mark it as applied or try again."
        )
        transition(session, app, "needs_action", note=app.action_reason)
    # A worker that died while reading a form must not leave it "preparing" forever: try again,
    # and ask the student only if it keeps failing.
    reading = await session.scalars(
        select(Application).where(
            Application.status == "preparing",
            Application.updated_at < now - PREPARING_STUCK_AFTER,
        )
    )
    for app in list(reading):
        retries = await _prepare_retries(session, app)
        if retries < PREPARE_RETRIES:
            transition(session, app, "preparing", note="Trying again: the worker was restarted.")
            app.updated_at = now  # restarts the wait
            await session.commit()
            job = "analyze_application" if app.channel == "form" else "prepare_application"
            await enqueue(job, str(app.id), retry=retries + 1)
            continue
        app.action_reason = (
            "FindIntern couldn't finish writing this email. Write it here or try again later."
            if app.channel == "email"
            else "FindIntern couldn't finish reading this form. Try reading it again."
        )
        transition(session, app, "needs_action", note=app.action_reason)
    await session.commit()
    return len(rows)


async def _prepare_retries(session: AsyncSession, app: Application) -> int:
    """Automatic tries since this read or draft started (a student's "read again" starts anew)."""
    started = await session.scalar(
        select(func.max(ApplicationEvent.at)).where(
            ApplicationEvent.application_id == app.id,
            ApplicationEvent.to_status == "preparing",
            ApplicationEvent.from_status != "preparing",
        )
    )
    retried = select(func.count()).where(
        ApplicationEvent.application_id == app.id,
        ApplicationEvent.from_status == "preparing",
        ApplicationEvent.to_status == "preparing",
    )
    if started is not None:
        retried = retried.where(ApplicationEvent.at >= started)
    return await session.scalar(retried) or 0


async def _send_one(session: AsyncSession, app: Application, now: datetime) -> str:
    check = await send_check(session, app, now)
    if not check.ok:
        if check.code in _HOLD:
            app.scheduled_at = now + timedelta(hours=1)
            await session.commit()
            return "held"
        if check.code == "closed":
            transition(session, app, "skipped", note=check.message)
        else:
            app.action_reason = check.message
            transition(session, app, "needs_action", note=check.message)
        await session.commit()
        return check.code

    if app.channel == "form":
        from app.services.applying.forms import submit_form  # needs Playwright; load lazily

        return await submit_form(session, app, now)

    settings = await session.get(UserSettings, app.user_id)
    config = personal_smtp(settings)
    assert config is not None  # send_check verified the settings
    profile = await session.get(Profile, app.user_id)
    attachments = []
    if app.attachment_path:
        path = resolve(app.user_id, app.attachment_path)
        if not path.exists():
            app.action_reason = "The tailored resume file is missing. Tailor it again, then send."
            transition(session, app, "needs_action", note=app.action_reason)
            await session.commit()
            return "missing_pdf"
        name = "_".join((profile.full_name if profile else "Resume").split()) or "Resume"
        attachments.append(Attachment(f"{name}_Resume.pdf", path.read_bytes()))

    app.attempts += 1
    transition(session, app, "submitting", note=f"Sending to {app.to_address}")
    await session.commit()  # point of no blind retry

    outgoing = OutgoingEmail(
        to=app.to_address, subject=app.subject, text=app.body,
        reply_to=config.username, attachments=attachments,
    )  # fmt: skip
    try:
        await send_email(
            session,
            outgoing,
            kind="application", user_id=app.user_id, config=config, raise_on_error=True,
        )  # fmt: skip
    except aiosmtplib.SMTPAuthenticationError as exc:
        assert settings is not None
        settings.smtp_verified = False
        app.action_reason = (
            explain_smtp_error(exc, config) + " Fix it in Settings, then send again."
        )
        transition(session, app, "needs_action", note=app.action_reason)
        await send_attention(
            session, app.user_id, "FindIntern couldn't send your application",
            "Your email provider rejected the login, so applications are on hold. "
            "Update your app password in Settings.", "/settings", "Open Settings",
        )  # fmt: skip
        await session.commit()
        return "auth"
    except (aiosmtplib.SMTPRecipientsRefused, aiosmtplib.SMTPSenderRefused) as exc:
        app.error = explain_smtp_error(exc, config)[:1000]
        transition(session, app, "failed", note=app.error)
        await session.commit()
        return "refused"
    except (aiosmtplib.SMTPException, OSError) as exc:
        # Connection-level failures happen before the server accepts the message.
        app.error = explain_smtp_error(exc, config)[:1000]
        if app.attempts < MAX_ATTEMPTS:
            app.scheduled_at = now + RETRY_DELAY * app.attempts
            transition(session, app, "queued", note=f"Will retry: {app.error}")
        else:
            transition(session, app, "failed", note=app.error)
        await session.commit()
        return "retry"

    app.message_id = outgoing.message_id
    app.error = ""
    transition(session, app, "submitted", note=f"Emailed {app.to_address}")
    await session.commit()
    return "sent"


async def dispatch_due(session: AsyncSession, now: datetime | None = None) -> dict[str, int]:
    """Send what's due: at most one email per student per run, keeping the gap between sends."""
    now = now or datetime.now(UTC)
    await recover_stuck(session, now)
    due = list(
        await session.scalars(
            select(Application)
            .where(Application.status == "queued", Application.scheduled_at <= now)
            .order_by(Application.scheduled_at)
            .limit(200)
            .with_for_update(skip_locked=True)
        )
    )
    results: dict[str, int] = {}
    seen_users = set()
    for app in due:
        if app.user_id in seen_users:
            continue
        seen_users.add(app.user_id)
        job = await session.get(Job, app.job_id)
        try:
            outcome = await _send_one(session, app, now)
        except Exception:  # never let one student's problem stop the others
            log.exception("dispatch failed for application %s (%s)", app.id, job and job.role)
            await session.rollback()
            outcome = "error"
        results[outcome] = results.get(outcome, 0) + 1
    return results
