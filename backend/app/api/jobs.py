import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import Select, func, or_, select

from app.api.settings import get_user_settings
from app.deps import SessionDep, VerifiedUser
from app.models import Job
from app.schemas.jobs import AlsoOn, JobDetail, JobOut, JobPage, SignalBrief
from app.services.signals import latest_by_company
from app.sources.normalize import normalize_company

router = APIRouter(prefix="/jobs", tags=["jobs"])


def filtered_jobs(
    q: str = "", source: str = "", job_type: str = "", workplace: str = "",
    paid_only: bool = False, min_stipend: int | None = None, status: str = "open",
    include_duplicates: bool = False, company_norm: str = "",
) -> Select[Job]:  # fmt: skip
    """The Jobs page filters. Saved searches (`services/watches.py`) follow the same rules."""
    stmt = select(Job)
    if company_norm:
        stmt = stmt.where(Job.company_norm == company_norm)
    if status != "all":
        stmt = stmt.where(Job.status == status)
    if not include_duplicates:
        stmt = stmt.where(Job.duplicate_of.is_(None))
    if source:
        stmt = stmt.where(Job.source == source)
    if job_type:
        stmt = stmt.where(Job.job_type == job_type)
    if workplace:
        stmt = stmt.where(Job.workplace == workplace)
    if paid_only:
        stmt = stmt.where(or_(Job.stipend_min.is_(None), Job.stipend_min > 0))
    if min_stipend:
        stmt = stmt.where(Job.stipend_max >= min_stipend)
    for term in q.split()[:6]:
        like = f"%{term}%"
        stmt = stmt.where(
            or_(Job.role.ilike(like), Job.company.ilike(like), Job.location.ilike(like),
                Job.description.ilike(like))
        )  # fmt: skip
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
    job_type: Literal["", "internship", "full_time", "part_time", "contract"] = "",
    workplace: Literal["", "remote", "hybrid", "onsite"] = "",
    paid_only: bool = False,
    min_stipend: Annotated[int | None, Query(ge=0)] = None,
    status: Literal["open", "closed", "expired", "all"] = "open",
    include_duplicates: bool = False,
    since: datetime | None = None,  # only jobs first seen after this ("new since last visit")
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> JobPage:
    company_norm = normalize_company(company) if company else ""
    stmt = filtered_jobs(q, source, job_type, workplace, paid_only, min_stipend, status,
                         include_duplicates, company_norm)  # fmt: skip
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
            stmt.order_by(Job.posted_at.desc().nulls_last(), Job.first_seen.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    items = await job_outs(session, rows)
    await session.commit()
    return JobPage(items=items, total=total, page=page, page_size=page_size, seen_at=seen_at,
                   new_count=new_count)  # fmt: skip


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
    return out
