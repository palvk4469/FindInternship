import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import Select, func, or_, select

from app.deps import SessionDep, VerifiedUser
from app.models import Job
from app.schemas.jobs import AlsoOn, JobDetail, JobOut, JobPage

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _filtered(
    q: str, source: str, job_type: str, workplace: str, paid_only: bool, min_stipend: int | None,
    status: str, include_duplicates: bool,
) -> Select[Job]:  # fmt: skip
    stmt = select(Job)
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


async def _also_on(session: SessionDep, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[AlsoOn]]:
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
    source: str = "",
    job_type: Literal["", "internship", "full_time", "part_time", "contract"] = "",
    workplace: Literal["", "remote", "hybrid", "onsite"] = "",
    paid_only: bool = False,
    min_stipend: Annotated[int | None, Query(ge=0)] = None,
    status: Literal["open", "closed", "expired", "all"] = "open",
    include_duplicates: bool = False,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> JobPage:
    stmt = _filtered(q, source, job_type, workplace, paid_only, min_stipend, status,
                     include_duplicates)  # fmt: skip
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(
        await session.scalars(
            stmt.order_by(Job.posted_at.desc().nulls_last(), Job.first_seen.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    also = await _also_on(session, [j.id for j in rows])
    items = []
    for job in rows:
        out = JobOut.model_validate(job)
        out.also_on = also.get(job.id, [])
        items.append(out)
    return JobPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/{job_id}")
async def get_job(job_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> JobDetail:
    job = await session.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    out = JobDetail.model_validate(job)
    out.also_on = (await _also_on(session, [job.id])).get(job.id, [])
    return out
