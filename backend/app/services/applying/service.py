"""Preparing applications and deciding whether one may be sent."""

import logging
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
from app.services.matching.visibility import visible_clause
from app.services.resume.ats import check_pdf
from app.services.resume.render import render_pdf
from app.services.resume.tailor import facts_hash, tailor
from app.sources import SOURCES
from app.storage import save_bytes

log = logging.getLogger(__name__)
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


async def cached_tailored(
    session: AsyncSession, user_id: uuid.UUID, job_id: uuid.UUID
) -> TailoredResume | None:
    """The tailored resume already written for this job, if the profile hasn't changed since."""
    profile = await session.get(Profile, user_id)
    row = await session.scalar(
        select(TailoredResume).where(
            TailoredResume.user_id == user_id, TailoredResume.job_id == job_id
        )
    )
    if profile is None or row is None or not row.pdf_path:
        return None
    return row if row.facts_hash == facts_hash(ProfileFacts.model_validate(profile.facts)) else None


async def ensure_tailored(
    session: AsyncSession, user: User, job: Job, *, confirmed_only: bool = True
) -> TailoredResume:
    """The tailored resume for this job, generated (or regenerated if facts changed) as needed.

    Anything FindIntern sends in the student's name needs facts they confirmed. A cover letter
    the student pastes into another site themselves (`confirmed_only=False`) may be written from
    the facts read off their resume: they see every word before using it."""
    profile = await session.get(Profile, user.id)
    if profile is None or (confirmed_only and not profile.facts_confirmed_at):
        raise ApplyError("Confirm your profile facts before applying.", "facts")
    facts = ProfileFacts.model_validate(profile.facts)
    if not facts.skills and not facts.experience and not facts.projects:
        raise ApplyError("Upload your resume first.", "facts")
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
    """Create the application for a match. Raises ApplyError if it can't or shouldn't be created.

    Auto mode (already in the worker) drafts it straight away. A student's tap must answer at
    once: tailoring takes an LLM call and a PDF, 15-90 s on a small server, so the application
    starts empty and `draft` fills it in the worker. Email applications start as `preparing`,
    forms as `preparing` (the form reader drafts first), hand-offs as `needs_action`: the
    student can open the listing while the cover letter is written."""
    job = await session.get(Job, match.job_id)
    if job is None or job.status != "open":
        raise ApplyError("This listing has closed.", "closed")
    existing = await existing_application(session, user.id, job)
    if existing is not None:
        raise ApplyError("You already have an application for this job.", "duplicate")
    address = email_address(job.apply_url) if job.apply_kind == "email" else ""
    form_url = form_url_for(job) if job.apply_kind == "ats_form" and not address else ""
    channel = "email" if address else "form" if form_url else "handoff"
    profile = await session.get(Profile, user.id)
    if profile is None:
        raise ApplyError("Upload your resume first.", "facts")
    # FindIntern sends email and form applications in the student's name, so they check the facts
    # it writes from first. On a hand-off the student submits it themselves: let them go now.
    if channel != "handoff" and not profile.facts_confirmed_at:
        raise ApplyError("Confirm your profile facts before applying.", "facts")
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
    )
    session.add(app)
    if auto:
        await _fill(session, user, app, job)
    elif channel == "handoff" and (ready := await cached_tailored(session, user.id, job.id)):
        app.body, app.attachment_path = ready.cover_letter, ready.pdf_path  # written ahead
    if app.channel == "email":
        if auto:
            transition(session, app, "ready", note=f"Prepared an email to {address}.")
        else:
            transition(session, app, "preparing", note="Writing your email…")
    elif app.channel == "form":
        transition(session, app, "preparing", note="Reading the application form…")
    else:
        app.action_reason = handoff_reason(job)
        transition(session, app, "needs_action", note=app.action_reason)
    match.decision = "shortlisted"
    await session.flush()
    return app


def handoff_reason(job: Job) -> str:
    source = SOURCES.get(job.source)
    site = source.display_name if source else job.source
    return f"Apply on {site}: open the listing, paste your cover letter if it asks for one, submit."


async def _fill(session: AsyncSession, user: User, app: Application, job: Job) -> None:
    tailored = await ensure_tailored(session, user, job, confirmed_only=app.channel != "handoff")
    app.body = app.body or tailored.cover_letter
    app.attachment_path = tailored.pdf_path


async def draft(session: AsyncSession, app: Application) -> bool:
    """Write the cover letter and tailored resume for an application created by `prepare`.
    Returns False if that failed, with the reason in `app.error`; the student can still apply
    (hand-offs) or write it themselves (email)."""
    if app.attachment_path:
        return True
    user = await session.get(User, app.user_id)
    job = await session.get(Job, app.job_id)
    assert user is not None and job is not None
    try:
        await _fill(session, user, app, job)
    except ApplyError as exc:
        app.error = str(exc)
        return False
    except Exception:
        log.warning("Drafting application %s failed", app.id, exc_info=True)
        app.error = "FindIntern couldn't write a cover letter this time."
        return False
    return True


PREDRAFT_TOP = 5  # best hand-off matches that get a cover letter before the student taps
PREDRAFT_PER_DAY = 5  # new ones per student a day: each is an LLM call
PREDRAFT_PER_RUN = 2  # spread over the hourly runs, within the free AI's per-minute limits


async def predraft(
    session: AsyncSession, user: User, now: datetime, per_run: int = PREDRAFT_PER_RUN
) -> int:
    """Write cover letters for the student's best matches on sites FindIntern can't submit to,
    so "Apply on Internshala" copies a ready letter in the same tap. Returns how many."""
    prefs_row = await session.get(Preferences, user.id)
    prefs = PreferencesData.model_validate(prefs_row.data if prefs_row else {})
    written_today = await session.scalar(
        select(func.count()).where(
            TailoredResume.user_id == user.id, TailoredResume.created_at > now - timedelta(days=1)
        )
    ) or 0  # fmt: skip
    budget = min(per_run, PREDRAFT_PER_DAY - written_today)
    if budget <= 0:
        return 0
    applied = select(Application.job_id).where(Application.user_id == user.id)
    rows = (
        (
            await session.execute(
                select(Job)
                .join(Match, Match.job_id == Job.id)
                .where(
                    Match.user_id == user.id,
                    Match.decision.in_(("new", "shortlisted")),
                    visible_clause(prefs.score_threshold),
                    Job.status == "open",
                    Job.apply_kind.not_in(("email", "ats_form")),
                    Job.id.not_in(applied),
                )
                .order_by(Match.score.desc())
                .limit(PREDRAFT_TOP)
            )
        )
        .scalars()
        .all()
    )
    written = 0
    for job in rows:
        if written >= budget:
            break
        if await cached_tailored(session, user.id, job.id):
            continue
        try:
            await ensure_tailored(session, user, job, confirmed_only=False)
            await session.commit()
        except ApplyError:
            await session.rollback()
            return written  # no resume facts yet: nothing to write from
        except Exception:
            log.warning("Pre-drafting for %s failed", job.id, exc_info=True)
            await session.rollback()
            return written  # likely the AI quota: try again on the next run
        written += 1
    return written


async def finish_draft(session: AsyncSession, app_id: uuid.UUID) -> str:
    """Worker side of a student's Apply tap, for email and hand-off applications."""
    from app.services.applying.notify import send_handoff

    app = await session.get(Application, app_id)
    if app is None:
        return "gone"
    ok = await draft(session, app)
    if app.channel == "email" and app.status == "preparing":
        if ok:
            transition(session, app, "ready", note=f"Prepared an email to {app.to_address}.")
        else:
            app.error = ""  # the reason below says it; `error` is for sending
            app.action_reason = (
                "FindIntern couldn't draft this email. Write it here, or skip the job and try "
                "again later."
            )
            transition(session, app, "needs_action", note=app.action_reason)
    elif app.channel == "handoff" and app.status == "needs_action":
        user = await session.get(User, app.user_id)
        job = await session.get(Job, app.job_id)
        assert user is not None and job is not None
        await send_handoff(session, user, app, job)
    await session.commit()
    return app.status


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
