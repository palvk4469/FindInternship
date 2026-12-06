"""Outreach: a student's personal email to someone at a company, from draft to sent.

Same safety rules as email applications: nothing goes out until the student presses Send, it's
sent from their own mailbox, it counts toward the same daily limit, and emails are spaced out.
On top of that: at most `PER_DAY` outreach emails a day, one active outreach per company, and
never to an address whose owner opted out.
"""

import logging
import random
import uuid
from datetime import UTC, datetime, timedelta

import aiosmtplib
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Application,
    CompanyContact,
    CompanySignal,
    Job,
    Outreach,
    Preferences,
    Profile,
    Resume,
    User,
    UserSettings,
)
from app.models.outreach import ACTIVE
from app.netguard import TargetRefused, check_personal_smtp
from app.schemas.preferences import PreferencesData
from app.schemas.profile import ProfileFacts
from app.services.applying.service import JITTER, ApplyError, Check, ensure_tailored
from app.services.contacts import _opted_out, emails_in
from app.services.contacts import visible as visible_contacts
from app.services.llm import for_user, get_llm
from app.services.mail import OutgoingEmail, send_email
from app.services.mail.sender import Attachment, explain_smtp_error, personal_smtp
from app.services.outreach import draft as drafting
from app.services.outreach.quality import BLOCK_BELOW, check
from app.sources.normalize import normalize_company
from app.storage import resolve

log = logging.getLogger(__name__)

FIRST_FOLLOWUP = timedelta(days=4)  # see followup.DELAYS
PER_DAY = 10  # cold emails a day, however high the application limit is
MAX_ATTEMPTS = 3
RETRY_DELAY = timedelta(minutes=15)
STUCK_AFTER = timedelta(minutes=10)


async def emails_sent_today(
    session: AsyncSession, user_id: uuid.UUID, now: datetime
) -> tuple[int, int]:
    """(applications, outreach) emailed or submitted by this student in the last 24 hours."""
    day_ago = now - timedelta(days=1)
    apps = await session.scalar(
        select(func.count()).where(
            Application.user_id == user_id,
            Application.status.in_(("submitting", "submitted", "replied")),
            Application.channel.in_(("email", "form")),
            Application.submitted_at > day_ago,
        )
    )
    outreach = await session.scalar(
        select(func.count()).where(
            Outreach.user_id == user_id,
            Outreach.status.in_(("sending", "sent", "replied")),
            Outreach.sent_at > day_ago,
        )
    )
    return apps or 0, outreach or 0


def score(o: Outreach) -> None:
    q = check(o.subject, o.body, o.company)
    o.quality, o.quality_notes = q.score, q.notes


async def _facts(session: AsyncSession, user_id: uuid.UUID) -> tuple[ProfileFacts, Profile]:
    profile = await session.get(Profile, user_id)
    if profile is None or not profile.facts_confirmed_at:
        raise ApplyError("Confirm your profile facts first: drafts use only what you confirmed.",
                         "facts")  # fmt: skip
    return ProfileFacts.model_validate(profile.facts), profile


async def _attachment(session: AsyncSession, user: User, job: Job | None) -> str:
    """The tailored resume for a job, else the student's newest uploaded resume."""
    if job is not None:
        try:
            return (await ensure_tailored(session, user, job)).pdf_path
        except ApplyError:
            pass
    latest = await session.scalar(
        select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc())
    )
    return latest.storage_path if latest else ""


async def write_draft(session: AsyncSession, user: User, o: Outreach) -> None:
    facts, profile = await _facts(session, user.id)
    job = await session.get(Job, o.job_id) if o.job_id else None
    signal = await session.get(CompanySignal, o.signal_id) if o.signal_id else None
    settings = await session.get(UserSettings, user.id)
    llm = for_user(get_llm(settings), user.id)
    d = await drafting.write(facts, o.company, job, signal, llm, to_name=o.to_name,
                             voice_sample=settings.voice_sample if settings else "")  # fmt: skip
    o.subject = d.subject
    o.body = drafting.full_body(d.body, o.company, o.to_name, profile)
    o.evidence, o.method = d.evidence, d.method
    score(o)


async def create(
    session: AsyncSession,
    user: User,
    *,
    company: str = "",
    job_id: uuid.UUID | None = None,
    signal_id: uuid.UUID | None = None,
    contact_id: uuid.UUID | None = None,
    to_address: str = "",
    to_name: str = "",
) -> Outreach:
    job = await session.get(Job, job_id) if job_id else None
    signal = await session.get(CompanySignal, signal_id) if signal_id else None
    contact = await session.get(CompanyContact, contact_id) if contact_id else None
    if contact and contact.owner_id not in (None, user.id):
        contact = None
    company = company.strip() or (job.company if job else signal.company if signal else
                                  contact.company if contact else "")  # fmt: skip
    norm = normalize_company(company)
    if not norm:
        raise ApplyError("Which company is this for?", "company")
    active = await session.scalar(
        select(Outreach).where(Outreach.user_id == user.id, Outreach.company_norm == norm,
                               Outreach.status.in_(ACTIVE))
    )  # fmt: skip
    if active is not None:
        raise ApplyError(
            f"You already have an email to {company} in progress.", f"exists:{active.id}"
        )
    if contact is None and not to_address.strip():  # the best published address, if any
        contact = next(iter(await visible_contacts(session, norm, user.id)), None)
    if contact is None and not to_address.strip() and job is not None:
        raw_apply = (
            job.apply_url.removeprefix("mailto:").split("?")[0]
            if job.apply_url.startswith("mailto:")
            else ""
        )
        candidates = emails_in(f"{raw_apply}\n{job.description}")
        blocked = await _opted_out(session, candidates)
        to_address = next((e for e in candidates if e not in blocked), "")
    if signal is None:  # the newest signal for this company makes the "why now"
        signal = await session.scalar(
            select(CompanySignal).where(CompanySignal.company_norm == norm)
            .order_by(CompanySignal.published_at.desc())
        )  # fmt: skip
    o = Outreach(
        user_id=user.id, company=company[:200], company_norm=norm, job_id=job.id if job else None,
        signal_id=signal.id if signal else None,
        to_address=(contact.email if contact else to_address.strip().lower())[:320],
        to_name=((contact.name if contact else "") or to_name.strip())[:200],
    )  # fmt: skip
    await write_draft(session, user, o)
    o.attachment_path = await _attachment(session, user, job)
    session.add(o)
    await session.commit()
    return o


async def send_check(
    session: AsyncSession, o: Outreach, now: datetime, *, override_quality: bool = False
) -> Check:
    prefs_row = await session.get(Preferences, o.user_id)
    prefs = PreferencesData.model_validate(prefs_row.data if prefs_row else {})
    settings = await session.get(UserSettings, o.user_id)
    if prefs.paused:
        return Check(False, "paused", "FindIntern is paused (Preferences).")
    if not o.to_address or "@" not in o.to_address:
        return Check(False, "address", "Add who this goes to.")
    if await _opted_out(session, [o.to_address]):
        return Check(False, "opted_out", "The owner of this address asked not to be contacted.")
    if o.quality < BLOCK_BELOW and not override_quality:
        return Check(False, "quality", f"This draft scores {o.quality}/100. Fix the notes first, "
                                       "or send it anyway.")  # fmt: skip
    config = personal_smtp(settings) if settings and settings.smtp_verified else None
    if config is None:
        return Check(False, "email", "Connect and test your email in Settings to send.")
    try:
        await check_personal_smtp(config.host, config.port, tls=config.starttls or config.use_tls)
    except TargetRefused as exc:
        return Check(False, "email", f"Your email settings can't be used: {exc}")
    apps, outreach = await emails_sent_today(session, o.user_id, now)
    if apps + outreach >= prefs.daily_cap:
        return Check(False, "daily_cap", f"Daily limit of {prefs.daily_cap} emails reached.")
    if outreach >= PER_DAY:
        return Check(False, "daily_cap", f"That's {PER_DAY} outreach emails today: the rest go "
                                         "tomorrow, so each one gets your best.")  # fmt: skip
    return Check(True)


async def queue(session: AsyncSession, o: Outreach, now: datetime) -> None:
    last = await session.scalar(
        select(func.max(Outreach.scheduled_at)).where(
            Outreach.user_id == o.user_id, Outreach.status.in_(("queued", "sending")),
            Outreach.id != o.id,
        )
    )  # fmt: skip
    gap = timedelta(seconds=random.uniform(*JITTER))  # noqa: S311
    o.scheduled_at = max(now, last + gap) if last else now
    o.status, o.error = "queued", ""


async def _send_one(session: AsyncSession, o: Outreach, now: datetime) -> str:
    result = await send_check(session, o, now, override_quality=True)  # checked when queued
    if not result.ok:
        if result.code in ("paused", "daily_cap"):
            o.scheduled_at = now + timedelta(hours=1)
        else:
            o.status, o.error = "draft", result.message
        await session.commit()
        return result.code
    settings = await session.get(UserSettings, o.user_id)
    config = personal_smtp(settings)
    assert config is not None and settings is not None
    profile = await session.get(Profile, o.user_id)
    attachments = []
    if o.attachment_path:
        path = resolve(o.user_id, o.attachment_path)
        if path.exists():
            name = "_".join((profile.full_name if profile else "Resume").split()) or "Resume"
            attachments.append(Attachment(f"{name}_Resume.pdf", path.read_bytes()))
    o.attempts += 1
    o.status = "sending"
    await session.commit()  # never blindly retried after this point
    outgoing = OutgoingEmail(to=o.to_address, subject=o.subject, text=o.body,
                             reply_to=config.username, attachments=attachments)  # fmt: skip
    try:
        await send_email(session, outgoing, kind="outreach", user_id=o.user_id, config=config,
                         raise_on_error=True)  # fmt: skip
    except aiosmtplib.SMTPAuthenticationError as exc:
        settings.smtp_verified = False
        o.status, o.error = "draft", explain_smtp_error(exc, config)[:1000]
        await session.commit()
        return "auth"
    except (aiosmtplib.SMTPRecipientsRefused, aiosmtplib.SMTPSenderRefused) as exc:
        o.status, o.error = "failed", explain_smtp_error(exc, config)[:1000]
        await session.commit()
        return "refused"
    except (aiosmtplib.SMTPException, OSError) as exc:
        o.error = explain_smtp_error(exc, config)[:1000]
        if o.attempts < MAX_ATTEMPTS:
            o.status, o.scheduled_at = "queued", now + RETRY_DELAY * o.attempts
        else:
            o.status = "failed"
        await session.commit()
        return "retry"
    o.status, o.sent_at, o.message_id, o.error = "sent", now, outgoing.message_id, ""
    o.thread_refs = [outgoing.message_id]
    o.next_followup_at = now + FIRST_FOLLOWUP
    await session.commit()
    return "sent"


async def dispatch_due(session: AsyncSession, now: datetime | None = None) -> dict[str, int]:
    """Send due outreach: one per student per run, like applications."""
    now = now or datetime.now(UTC)
    stuck = await session.scalars(
        select(Outreach).where(
            Outreach.status == "sending", Outreach.updated_at < now - STUCK_AFTER
        )
    )
    for o in stuck:  # we can't know if it went out: let the student check, never resend
        o.status = "draft"
        o.error = "We couldn't confirm whether this was sent. Check your Sent folder first."
    await session.commit()
    due = list(
        await session.scalars(
            select(Outreach).where(Outreach.status == "queued", Outreach.scheduled_at <= now)
            .order_by(Outreach.scheduled_at).limit(200).with_for_update(skip_locked=True)
        )
    )  # fmt: skip
    results: dict[str, int] = {}
    seen: set[uuid.UUID] = set()
    for o in due:
        if o.user_id in seen:
            continue
        seen.add(o.user_id)
        try:
            outcome = await _send_one(session, o, now)
        except Exception:
            log.exception("outreach %s failed", o.id)
            await session.rollback()
            outcome = "error"
        results[outcome] = results.get(outcome, 0) + 1
    return results
