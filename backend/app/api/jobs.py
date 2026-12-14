import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import ColumnElement, Select, func, or_, select

from app.api.settings import get_user_settings
from app.deps import SessionDep, VerifiedUser
from app.models import Job
from app.ratelimit import limit
from app.schemas.jobs import AlsoOn, JobDetail, JobOut, JobPage, SignalBrief, Understood
from app.services.ask import Base, ask, examples
from app.services.companies import guide_for
from app.services.matching.effort import effort_rank_sql
from app.services.places import place_clause
from app.services.search import JobKind, asks_at_most, kind_clause, mentions, read_query, title_rank
from app.services.signals import latest_by_company
from app.sources.normalize import normalize_company

router = APIRouter(prefix="/jobs", tags=["jobs"])

# "relevance" puts jobs whose title has the search words first; with no search it is "newest".
JobSort = Literal["relevance", "newest", "oldest", "stipend", "deadline", "effort"]


def listing_timestamp() -> ColumnElement[datetime]:
    return func.coalesce(Job.posted_at, Job.first_seen)


def job_order_by(sort: JobSort = "newest", q: str = "") -> tuple[ColumnElement[Any], ...]:
    ts = listing_timestamp()
    if sort == "relevance" and (terms := read_query(q).terms):
        return (title_rank(terms), ts.desc(), Job.first_seen.desc())
    if sort == "oldest":
        return (ts.asc(), Job.first_seen.asc())
    if sort == "stipend":
        return (Job.stipend_max.desc().nulls_last(), ts.desc())
    if sort == "deadline":
        return (Job.deadline.asc().nulls_last(), ts.desc())
    if sort == "effort":
        return (effort_rank_sql(), ts.desc())
    return (ts.desc(), Job.first_seen.desc())


def filtered_jobs(
    q: str = "", source: str = "", job_type: str = "", workplace: str = "",
    paid_only: bool = False, min_stipend: int | None = None, status: str = "open",
    include_duplicates: bool = False, company_norm: str = "",
    max_age_days: int | None = None, location: str = "", max_years: int | None = None,
) -> Select[Job]:  # fmt: skip
    """The Jobs page filters. Saved searches (`services/watches.py`) follow the same rules."""
    query = read_query(q, job_type, workplace)
    # Filters named in the sentence ("above 20k in pune"), unless the matching filter is set.
    location = location or query.location
    min_stipend = min_stipend or query.min_pay
    max_years = query.max_years if max_years is None else max_years
    max_age_days = max_age_days or query.max_age_days
    paid_only = paid_only or query.paid_only
    stmt = select(Job)
    if company_norm:
        stmt = stmt.where(Job.company_norm == company_norm)
    if status != "all":
        stmt = stmt.where(Job.status == status)
    if not include_duplicates:
        stmt = stmt.where(Job.duplicate_of.is_(None))
    if source:
        stmt = stmt.where(Job.source == source)
    if (kind := kind_clause(query.kind)) is not None:
        stmt = stmt.where(kind)
    if query.workplace:
        stmt = stmt.where(Job.workplace == query.workplace)
    if location.strip():
        stmt = stmt.where(place_clause(location))
    if max_years is not None:
        stmt = stmt.where(asks_at_most(max_years))
    if paid_only:
        stmt = stmt.where(or_(Job.stipend_min.is_(None), Job.stipend_min > 0))
    if min_stipend:
        stmt = stmt.where(Job.stipend_max >= min_stipend)
    if max_age_days is not None:
        cutoff = datetime.now(UTC) - timedelta(days=max_age_days)
        stmt = stmt.where(listing_timestamp() >= cutoff)
    for term in query.terms:
        stmt = stmt.where(mentions(term))
    return stmt


async def job_outs(session: SessionDep, rows: list[Job]) -> list[JobOut]:
    """Jobs as listed: with the other sites each is on and the company's latest hiring signal."""
    also = await also_on_map(session, [j.id for j in rows])
    signals = await latest_by_company(session, [j.company_norm for j in rows], datetime.now(UTC))
    items = []
    for job in rows:
        out = JobOut.model_validate(job)
        out.also_on = also.get(job.id, [])
        sig = signals.get(job.company_norm)
        out.signal = SignalBrief.model_validate(sig) if sig else None
        items.append(out)
    return items


async def also_on_map(session: SessionDep, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[AlsoOn]]:
    out: dict[uuid.UUID, list[AlsoOn]] = {}
    if not ids:
        return out
    rows = await session.execute(
        select(Job.duplicate_of, Job.source, Job.url).where(
            Job.duplicate_of.in_(ids), Job.status == "open"
        )
    )
    for root_id, source, url in rows:
        if root_id is not None:
            out.setdefault(root_id, []).append(AlsoOn(source=source, url=url))
    return out


@router.get("")
async def list_jobs(
    user: VerifiedUser,
    session: SessionDep,
    q: Annotated[str, Query(max_length=200)] = "",
    company: Annotated[str, Query(max_length=200)] = "",
    source: str = "",
    job_type: JobKind = "",
    workplace: Literal["", "remote", "hybrid", "onsite"] = "",
    paid_only: bool = False,
    min_stipend: Annotated[int | None, Query(ge=0)] = None,
    status: Literal["open", "closed", "expired", "all"] = "open",
    include_duplicates: bool = False,
    max_age_days: Annotated[int | None, Query(ge=1, le=3650)] = None,
    location: Annotated[str, Query(max_length=100)] = "",
    max_years: Annotated[int | None, Query(ge=0, le=50)] = None,
    sort: JobSort = "relevance",
    since: datetime | None = None,  # only jobs first seen after this ("new since last visit")
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> JobPage:
    company_norm = normalize_company(company) if company else ""
    stmt = filtered_jobs(q, source, job_type, workplace, paid_only, min_stipend, status,
                         include_duplicates, company_norm, max_age_days, location,
                         max_years)  # fmt: skip
    if since:
        stmt = stmt.where(Job.first_seen > since)
    seen_at = (await get_user_settings(session, user.id)).jobs_seen_at
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    new_count = 0
    if seen_at:
        new_count = await session.scalar(
            select(func.count()).select_from(
                filtered_jobs(status="open").where(Job.first_seen > seen_at).subquery()
            )
        ) or 0  # fmt: skip
    rows = list(
        await session.scalars(
            stmt.order_by(*job_order_by(sort, q)).offset((page - 1) * page_size).limit(page_size)
        )
    )
    items = await job_outs(session, rows)
    await session.commit()
    return JobPage(items=items, total=total, page=page, page_size=page_size, seen_at=seen_at,
                   new_count=new_count)  # fmt: skip


AskText = Annotated[str, Query(min_length=1, max_length=300)]


def ask_base(
    job_type: JobKind = "",
    workplace: Literal["", "remote", "hybrid", "onsite"] = "",
    location: Annotated[str, Query(max_length=100)] = "",
    min_stipend: Annotated[int | None, Query(ge=0, le=10_000_000)] = None,
    max_years: Annotated[int | None, Query(ge=0, le=50)] = None,
    max_age_days: Annotated[int | None, Query(ge=1, le=3650)] = None,
    paid_only: bool = False,
) -> Base:
    """The filters already on the page, which the question's words change."""
    return Base(job_type, workplace, location, min_stipend, max_years, max_age_days, paid_only)


@router.get("/ask", dependencies=[Depends(limit("ask", per_user=(120, 3600)))])
async def ask_jobs(
    text: AskText, user: VerifiedUser, session: SessionDep, base: Annotated[Base, Depends(ask_base)]
) -> Understood:
    """Read a plain-words question as filters. The page then lists `/jobs` with them."""
    return await ask(session, text, base, user.id, allow_ai=True)


@router.get("/ask/examples")
async def ask_examples(user: VerifiedUser, session: SessionDep) -> list[str]:
    """Questions to tap, built from the student's own profile."""
    return await examples(session, user.id)


@router.post("/seen", status_code=204)
async def mark_seen(user: VerifiedUser, session: SessionDep) -> Response:
    """The student has looked at the Jobs page: what's listed now is no longer "new"."""
    row = await get_user_settings(session, user.id)
    row.jobs_seen_at = datetime.now(UTC)
    await session.commit()
    return Response(status_code=204)


@router.get("/{job_id}")
async def get_job(job_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> JobDetail:
    job = await session.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    out = JobDetail.model_validate(job)
    out.also_on = (await also_on_map(session, [job.id])).get(job.id, [])
    sig = (await latest_by_company(session, [job.company_norm], datetime.now(UTC))).get(
        job.company_norm
    )
    out.signal = SignalBrief.model_validate(sig) if sig else None
    out.hiring = guide_for(job.company_norm)
    return out
