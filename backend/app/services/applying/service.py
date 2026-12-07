"""Preparing applications and deciding whether one may be sent."""

import random
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.appliers.browser import form_url_for
from app.models import (
    Application,
    Job,
    Match,
    Outreach,
    Preferences,
    Profile,
    TailoredResume,
    User,
    UserSettings,
)
from app.netguard import TargetRefused, check_personal_smtp
from app.schemas.preferences import PreferencesData
from app.schemas.profile import ProfileFacts
from app.services.applying.state import transition
from app.services.llm import for_user, get_llm
from app.services.mail.sender import personal_smtp
from app.services.resume.ats import check_pdf
from app.services.resume.render import render_pdf
from app.services.resume.tailor import facts_hash, tailor
from app.sources import SOURCES
from app.storage import save_bytes

JITTER = (75, 180)  # seconds between two emails from the same student
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


class ApplyError(Exception):
    """Shown to the student."""

    def __init__(self, message: str, code: str = "error") -> None:
        super().__init__(message)
        self.code = code


async def duplicate_group(session: AsyncSession, job: Job) -> list[uuid.UUID]:
    """The job, its root, and every listing linked to either: the same opening on any site."""
    root = job.duplicate_of or job.id
    ids = set(
        await session.scalars(select(Job.id).where(or_(Job.id == root, Job.duplicate_of == root)))
    )
    return list(ids | {job.id})


async def existing_application(
    session: AsyncSession, user_id: uuid.UUID, job: Job
) -> Application | None:
    return await session.scalar(
        select(Application).where(
            Application.user_id == user_id,
            Application.job_id.in_(await duplicate_group(session, job)),
        )
    )


def email_address(apply_url: str) -> str:
    address = apply_url.removeprefix("mailto:").split("?")[0].strip()
    return address if EMAIL.fullmatch(address) else ""


async def ensure_tailored(session: AsyncSession, user: User, job: Job) -> TailoredResume:
    """The tailored resume for this job, generated (or regenerated if facts changed) as needed."""
    profile = await session.get(Profile, user.id)
    if profile is None or not profile.facts_confirmed_at:
        raise ApplyError("Confirm your profile facts before applying.", "facts")
    facts = ProfileFacts.model_validate(profile.facts)
    row = await session.scalar(
        select(TailoredResume).where(
            TailoredResume.user_id == user.id, TailoredResume.job_id == job.id
        )
    )
    if row is not None and row.facts_hash == facts_hash(facts) and row.pdf_path:
        return row
    llm = for_user(get_llm(await session.get(UserSettings, user.id)), user.id)
    result = await tailor(facts, profile, job, llm)
    pdf = await render_pdf(profile, facts, result.content, user.email)
    ats = await check_pdf(pdf, job, facts, result.added_skills)
    path = save_bytes(user.id, "tailored", f"{job.id}.pdf", pdf)
    if row is None:
        row = TailoredResume(user_id=user.id, job_id=job.id)
        session.add(row)
    row.method, row.content = result.method, result.content.model_dump()
    row.cover_letter = result.cover_letter
    row.guard_report = {"issues": [i.model_dump() for i in result.issues], "ats": ats.as_dict()}
    row.pdf_path, row.facts_hash = path, facts_hash(facts)
    await session.flush()
    return row


def subject_for(job: Job, profile: Profile) -> str:
    name = profile.full_name or "Applicant"
    return " ".join(f"Application for {job.role} – {name}".split())[:300]


async def prepare(
    session: AsyncSession, user: User, match: Match, *, auto: bool = False
) -> Application:
    """Create the application for a match. Email applications start as `ready` (review mode)
    and hand-offs as `needs_action`. Raises ApplyError if it can't or shouldn't be created."""
    job = await session.get(Job, match.job_id)
    if job is None or job.status != "open":
        raise ApplyError("This listing has closed.", "closed")
    existing = await existing_application(session, user.id, job)
    if existing is not None:
        raise ApplyError("You already have an application for this job.", "duplicate")
    tailored = await ensure_tailored(session, user, job)
    profile = await session.get(Profile, user.id)
    assert profile is not None
    address = email_address(job.apply_url) if job.apply_kind == "email" else ""
    form_url = form_url_for(job) if job.apply_kind == "ats_form" and not address else ""
    channel = "email" if address else "form" if form_url else "handoff"
    app = Application(
        id=uuid.uuid4(),
        user_id=user.id,
        job_id=job.id,
        match_id=match.id,
        company_norm=job.company_norm,
        source=job.source,
        channel=channel,
        form_url=form_url,
        status="",
        auto=auto,
        to_address=address,
        subject=subject_for(job, profile),
        body=tailored.cover_letter,
        attachment_path=tailored.pdf_path,
    )
    session.add(app)
    if app.channel == "email":
        transition(session, app, "ready", note=f"Prepared an email to {address}.")
    elif app.channel == "form":
        transition(session, app, "preparing", note="Reading the application form…")
    else:
        source = SOURCES.get(job.source)
        site = source.display_name if source else job.source
        app.action_reason = f"Apply on {site}: FindIntern prepared everything, but you submit it."
        transition(session, app, "needs_action", note=app.action_reason)
    match.decision = "shortlisted"
    await session.flush()
    return app


@dataclass
class Check:
    ok: bool
    code: str = ""
    message: str = ""


async def send_check(
    session: AsyncSession, app: Application, now: datetime, *, override_cooldown: bool = False
) -> Check:
    """May this email application be sent right now?"""
    job = await session.get(Job, app.job_id)
    prefs_row = await session.get(Preferences, app.user_id)
    prefs = PreferencesData.model_validate(prefs_row.data if prefs_row else {})
    settings = await session.get(UserSettings, app.user_id)
    if job is None or job.status != "open":
        return Check(False, "closed", "The listing closed before it could be sent.")
    if prefs.paused:
        return Check(False, "paused", "FindIntern is paused (Preferences).")
    if settings is None or not settings.smtp_verified:
        return Check(
            False, "email", "Connect and test your email in Settings to send applications."
        )

    if app.channel == "email":
        config = personal_smtp(settings)
        if config is None:
            return Check(False, "email", "Connect and test your email in Settings to send.")
        try:
            await check_personal_smtp(
                config.host, config.port, tls=config.starttls or config.use_tls
            )
        except TargetRefused as exc:
            return Check(False, "email", f"Your email settings can't be used: {exc}")

    day_ago = now - timedelta(days=1)
    sent_today = select(func.count()).where(
        Application.user_id == app.user_id,
        Application.id != app.id,
        Application.status.in_(("submitting", "submitted", "replied")),
        Application.channel.in_(("email", "form")),
        Application.submitted_at > day_ago,
    )
    outreach_today = await session.scalar(
        select(func.count()).where(
            Outreach.user_id == app.user_id,
            Outreach.status.in_(("sending", "sent", "replied")),
            Outreach.sent_at > day_ago,
        )
    )  # outreach emails share the daily limit
    if (await session.scalar(sent_today) or 0) + (outreach_today or 0) >= prefs.daily_cap:
        return Check(False, "daily_cap", f"Daily limit of {prefs.daily_cap} applications reached.")
    per_source = sent_today.where(Application.source == app.source)
    if (await session.scalar(per_source) or 0) >= prefs.per_source_daily_cap:
        return Check(False, "source_cap", "Daily limit for this job site reached.")
    if prefs.company_cooldown_days and not override_cooldown:
        recent = await session.scalar(
            select(func.count()).where(
                Application.user_id == app.user_id,
                Application.id != app.id,
                Application.company_norm == app.company_norm,
                Application.status.in_(("queued", "submitting", "submitted", "replied")),
                Application.updated_at > now - timedelta(days=prefs.company_cooldown_days),
            )
        )
        if recent:
            return Check(
                False, "cooldown",
                f"You applied to this company in the last {prefs.company_cooldown_days} days.",
            )  # fmt: skip
    return Check(True)


async def schedule(session: AsyncSession, app: Application, now: datetime) -> None:
    """Queue with a random gap after the student's previous queued email."""
    last = await session.scalar(
        select(func.max(Application.scheduled_at)).where(
            Application.user_id == app.user_id,
            Application.status.in_(("queued", "submitting")),
            Application.id != app.id,
        )
    )
    gap = timedelta(seconds=random.uniform(*JITTER))  # noqa: S311
    app.scheduled_at = max(now, last + gap) if last else now
