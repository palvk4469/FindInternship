import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import ColumnElement, String, cast, func, or_, select

from app.api.jobs import listing_timestamp
from app.deps import SessionDep, VerifiedUser
from app.models import (
    Application,
    Job,
    Match,
    MatchRun,
    Preferences,
    Profile,
    Resume,
    TailoredResume,
    UserSettings,
)
from app.ratelimit import limit
from app.schemas.auth import Message
from app.schemas.jobs import JobOut
from app.schemas.matching import (
    DecisionUpdate,
    FeedbackUpdate,
    MatchOut,
    MatchPage,
    MatchRunOut,
    MatchStatus,
)
from app.schemas.preferences import PreferencesData
from app.schemas.profile import ProfileFacts
from app.schemas.tailoring import (
    AtsReportOut,
    CoverLetterUpdate,
    GuardIssue,
    TailoredContent,
    TailoredOut,
)
from app.services.companies import guide_for, has_process
from app.services.llm import for_user, get_llm, llm_available, shared_ai_status
from app.services.matching.effort import effort_rank_sql
from app.services.matching.filters import REASONS
from app.services.matching.visibility import visible_clause
from app.services.places import escape_like, place_clause
from app.services.resume.ats import check_pdf
from app.services.resume.render import RenderError, render_pdf
from app.services.resume.tailor import facts_hash, tailor
from app.services.search import JobKind, asks_at_most, kind_clause, mentions, read_query
from app.storage import resolve, save_bytes
from app.workers.queue import enqueue

router = APIRouter(prefix="/matches", tags=["matches"])


async def _owned(session: SessionDep, user_id: uuid.UUID, match_id: uuid.UUID) -> Match:
    match = await session.get(Match, match_id)
    if match is None or match.user_id != user_id:
        raise HTTPException(404, "Match not found")
    return match


@router.get("/status")
async def match_status(user: VerifiedUser, session: SessionDep) -> MatchStatus:
    run = await session.scalar(
        select(MatchRun)
        .where(MatchRun.user_id == user.id)
        .order_by(MatchRun.started_at.desc())
        .limit(1)
    )
    counts = dict(
        (
            await session.execute(
                select(Match.decision, func.count())
                .join(Job, Job.id == Match.job_id)
                .where(Match.user_id == user.id, Job.status == "open")
                .group_by(Match.decision)
            )
        ).all()
    )
    profile = await session.get(Profile, user.id)
    settings_row = await session.get(UserSettings, user.id)
    _, _, exhausted, own_key = await shared_ai_status(settings_row, user.id)
    return MatchStatus(
        last_run=MatchRunOut.model_validate(run) if run else None,
        reasons=REASONS,
        counts=counts,
        facts_confirmed=bool(profile and profile.facts_confirmed_at),
        llm_available=llm_available(settings_row),
        shared_ai_exhausted=exhausted,
        using_own_key=own_key,
    )


@router.post(
    "/refresh",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit("refresh", per_user=(12, 3600)))],
)
async def refresh(user: VerifiedUser) -> Message:
    await enqueue("match_user", str(user.id))
    return Message(message="Finding matches… this takes a minute.")


@router.get("")
async def list_matches(
    user: VerifiedUser,
    session: SessionDep,
    decision: Literal["new", "shortlisted", "dismissed", "all"] = "new",
    min_score: Annotated[int | None, Query(ge=0, le=100)] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    job_type: JobKind = "",
    workplace: Annotated[list[Literal["remote", "hybrid", "onsite"]] | None, Query()] = None,
    source: Annotated[list[str] | None, Query(max_length=20)] = None,
    location: Annotated[str | None, Query(max_length=100)] = None,
    max_years: Annotated[int | None, Query(ge=0, le=50)] = None,
    min_stipend: Annotated[int | None, Query(ge=0, le=10_000_000)] = None,
    max_age_days: Annotated[int | None, Query(ge=1, le=3650)] = None,
    sort: Literal["best", "newest", "oldest", "stipend", "deadline", "effort"] = "best",
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> MatchPage:
    prefs_row = await session.get(Preferences, user.id)
    threshold = PreferencesData.model_validate(prefs_row.data if prefs_row else {}).score_threshold
    stmt = (
        select(Match, Job)
        .join(Job, Job.id == Match.job_id)
        .where(Match.user_id == user.id, Job.status == "open")
    )
    if decision != "all":
        stmt = stmt.where(Match.decision == decision)
    if decision == "new":
        # A score typed into the filter applies as given; otherwise use the student's own
        # threshold, lower for keyword-only scores (see matching/visibility.py).
        stmt = stmt.where(
            Match.score >= min_score if min_score is not None else visible_clause(threshold)
        )
    asked = read_query(q or "", job_type)
    location = location or asked.location or None
    min_stipend = min_stipend or asked.min_pay
    max_years = asked.max_years if max_years is None else max_years
    max_age_days = max_age_days or asked.max_age_days
    for term in asked.terms:
        in_skills = cast(Job.skills, String).ilike(f"%{escape_like(term)}%", escape="\\")
        stmt = stmt.where(or_(mentions(term), in_skills))
    if asked.workplace:
        stmt = stmt.where(Job.workplace == asked.workplace)
    if (kind := kind_clause(asked.kind)) is not None:
        stmt = stmt.where(kind)
    if workplace:
        stmt = stmt.where(Job.workplace.in_(workplace))
    if source:
        stmt = stmt.where(Job.source.in_(source))
    if location and location.strip():
        stmt = stmt.where(place_clause(location))
    if max_years is not None:
        stmt = stmt.where(asks_at_most(max_years))
    if min_stipend:
        # Only listings that state a stipend can be shown to meet a minimum.
        stmt = stmt.where(Job.stipend_max >= min_stipend)
    if max_age_days is not None:
        cutoff = datetime.now(UTC) - timedelta(days=max_age_days)
        stmt = stmt.where(listing_timestamp() >= cutoff)
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order: tuple[ColumnElement[Any], ...]
    ts = listing_timestamp()
    if sort == "newest":
        order = (ts.desc(), Match.score.desc())
    elif sort == "oldest":
        order = (ts.asc(), Match.score.desc())
    elif sort == "stipend":
        order = (Job.stipend_max.desc().nulls_last(), Match.score.desc())
    elif sort == "deadline":
        order = (Job.deadline.asc().nulls_last(), Match.score.desc())
    elif sort == "effort":
        order = (effort_rank_sql(), Match.score.desc(), ts.desc())
    else:
        # Scores within 5 points count as equal, and then the easiest to apply to comes first.
        order = (
            (Match.score / 5).desc(),
            effort_rank_sql(),
            Match.score.desc(),
            Job.posted_at.desc().nulls_last(),
        )
    rows = (
        await session.execute(stmt.order_by(*order).offset((page - 1) * page_size).limit(page_size))
    ).all()
    resume_labels = dict(
        (
            await session.execute(select(Resume.id, Resume.label).where(Resume.user_id == user.id))
        ).all()
    )
    applications = {
        job_id: (app_id, app_status)
        for app_id, job_id, app_status in await session.execute(
            select(Application.id, Application.job_id, Application.status).where(
                Application.user_id == user.id
            )
        )
    }
    tailored = dict(
        (
            await session.execute(
                select(TailoredResume.job_id, TailoredResume.cover_letter).where(
                    TailoredResume.user_id == user.id,
                    TailoredResume.job_id.in_([j.id for _, j in rows]),
                )
            )
        ).all()
    )
    items = [
        _match_out(
            m,
            j,
            resume_labels.get(m.resume_id) if m.resume_id else None,
            applications.get(j.id, (None, None)),
            j.id in tailored,
            tailored.get(j.id, ""),
        )
        for m, j in rows
    ]
    return MatchPage(items=items, total=total, page=page, page_size=page_size)


def _match_out(
    m: Match,
    j: Job,
    resume_label: str | None,
    app_info: tuple[uuid.UUID | None, str | None],
    has_tailored: bool,
    cover_letter: str = "",
) -> MatchOut:
    return MatchOut(
        id=m.id,
        score=m.score,
        keyword_score=m.keyword_score,
        method=m.method,
        reasons=m.reasons,
        decision=m.decision,
        feedback=m.feedback,
        resume_id=m.resume_id,
        resume_label=resume_label,
        has_tailored=has_tailored,
        cover_letter=cover_letter if j.apply_kind not in ("email", "ats_form") else "",
        application_id=app_info[0],
        application_status=app_info[1],
        has_guide=has_process(guide_for(j.company_norm)),
        updated_at=m.updated_at,
        job=JobOut.model_validate(j),
    )


@router.get("/{match_id}")
async def get_match(match_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> MatchOut:
    m = await _owned(session, user.id, match_id)
    j = await session.get(Job, m.job_id)
    assert j is not None
    resume_label = (
        await session.scalar(select(Resume.label).where(Resume.id == m.resume_id))
        if m.resume_id
        else None
    )
    app_row = (
        await session.execute(
            select(Application.id, Application.status).where(
                Application.user_id == user.id, Application.job_id == j.id
            )
        )
    ).first()
    letter = await session.scalar(
        select(TailoredResume.cover_letter).where(
            TailoredResume.user_id == user.id, TailoredResume.job_id == j.id
        )
    )
    app_info: tuple[uuid.UUID | None, str | None] = (
        (app_row[0], app_row[1]) if app_row else (None, None)
    )
    return _match_out(m, j, resume_label, app_info, letter is not None, letter or "")


@router.put("/{match_id}/feedback")
async def set_feedback(
    match_id: uuid.UUID, body: FeedbackUpdate, user: VerifiedUser, session: SessionDep
) -> Message:
    """ "Was this match useful?" Kept apart from shortlisting and dismissing, which are about
    the job. This one tells us whether the matching is any good."""
    match = await _owned(session, user.id, match_id)
    match.feedback = body.feedback
    await session.commit()
    return Message(message="Thanks, that helps.")


@router.patch("/{match_id}")
async def set_decision(
    match_id: uuid.UUID, body: DecisionUpdate, user: VerifiedUser, session: SessionDep
) -> Message:
    match = await _owned(session, user.id, match_id)
    match.decision = body.decision
    await session.commit()
    return Message(message={"shortlisted": "Shortlisted.", "dismissed": "Dismissed.",
                            "new": "Moved back to new."}[body.decision])  # fmt: skip


def _tailored_out(row: TailoredResume, current_hash: str) -> TailoredOut:
    return TailoredOut(
        id=row.id,
        method=row.method,
        content=TailoredContent.model_validate(row.content),
        cover_letter=row.cover_letter,
        issues=[GuardIssue.model_validate(i) for i in row.guard_report.get("issues", [])],
        ats=AtsReportOut.model_validate(ats) if (ats := row.guard_report.get("ats")) else None,
        pdf_ready=bool(row.pdf_path),
        stale=row.facts_hash != current_hash,
        updated_at=row.updated_at,
    )


async def _facts_profile(session: SessionDep, user_id: uuid.UUID) -> tuple[Profile, ProfileFacts]:
    profile = await session.get(Profile, user_id)
    if profile is None or not profile.facts_confirmed_at:
        raise HTTPException(
            409, "Confirm your profile facts first. Tailoring only uses confirmed facts."
        )
    return profile, ProfileFacts.model_validate(profile.facts)


@router.post("/{match_id}/tailor", dependencies=[Depends(limit("tailor", per_user=(40, 3600)))])
async def tailor_match(match_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> TailoredOut:
    match = await _owned(session, user.id, match_id)
    job = await session.get(Job, match.job_id)
    assert job is not None
    profile, facts = await _facts_profile(session, user.id)
    llm = for_user(get_llm(await session.get(UserSettings, user.id)), user.id)
    result = await tailor(facts, profile, job, llm)
    try:
        pdf = await render_pdf(profile, facts, result.content, user.email)
    except RenderError as exc:
        raise HTTPException(500, str(exc)) from None
    ats = await check_pdf(pdf, job, facts, result.added_skills)
    path = save_bytes(user.id, "tailored", f"{job.id}.pdf", pdf)
    row = await session.scalar(
        select(TailoredResume).where(
            TailoredResume.user_id == user.id, TailoredResume.job_id == job.id
        )
    )
    if row is None:
        row = TailoredResume(user_id=user.id, job_id=job.id)
        session.add(row)
    row.method = result.method
    row.content = result.content.model_dump()
    row.cover_letter = result.cover_letter
    row.guard_report = {"issues": [i.model_dump() for i in result.issues], "ats": ats.as_dict()}
    row.pdf_path = path
    row.facts_hash = facts_hash(facts)
    await session.commit()
    await session.refresh(row)
    return _tailored_out(row, row.facts_hash)


async def _tailored(session: SessionDep, user_id: uuid.UUID, match: Match) -> TailoredResume:
    row = await session.scalar(
        select(TailoredResume).where(
            TailoredResume.user_id == user_id, TailoredResume.job_id == match.job_id
        )
    )
    if row is None:
        raise HTTPException(404, "Not tailored yet")
    return row


@router.get("/{match_id}/tailored")
async def get_tailored(match_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> TailoredOut:
    match = await _owned(session, user.id, match_id)
    row = await _tailored(session, user.id, match)
    profile = await session.get(Profile, user.id)
    current = facts_hash(ProfileFacts.model_validate(profile.facts if profile else {}))
    return _tailored_out(row, current)


@router.put("/{match_id}/tailored/cover-letter")
async def update_cover_letter(
    match_id: uuid.UUID, body: CoverLetterUpdate, user: VerifiedUser, session: SessionDep
) -> TailoredOut:
    """The student's own edits are trusted; they're the author."""
    match = await _owned(session, user.id, match_id)
    row = await _tailored(session, user.id, match)
    row.cover_letter = body.cover_letter.strip()
    await session.commit()
    await session.refresh(row)
    return _tailored_out(row, row.facts_hash)


@router.get("/{match_id}/tailored/pdf")
async def download_pdf(
    match_id: uuid.UUID, user: VerifiedUser, session: SessionDep
) -> FileResponse:
    match = await _owned(session, user.id, match_id)
    row = await _tailored(session, user.id, match)
    path = resolve(user.id, row.pdf_path)
    if not path.exists():
        raise HTTPException(404, "PDF missing; tailor again.")
    job = await session.get(Job, match.job_id)
    profile = await session.get(Profile, user.id)
    name = "_".join((profile.full_name if profile else "Resume").split()) or "Resume"
    company = "_".join((job.company if job else "").split())[:40]
    return FileResponse(path, media_type="application/pdf", filename=f"{name}_{company}.pdf")
