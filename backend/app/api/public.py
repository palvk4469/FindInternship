"""What visitors can see before signing up: open jobs (read-only) and a few counts.

Nothing here is personal. Matching, tailoring, alerts and applying need an account.
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.jobs import JobSort, filtered_jobs, job_order_by, job_outs
from app.config import get_settings
from app.deps import SessionDep
from app.ratelimit import limit
from app.schemas.jobs import JobOut

router = APIRouter(prefix="/public", tags=["public"])

PAGE_SIZE = 20
MAX_PAGE = 25  # the newest 500 jobs; search narrows the rest
CACHE = "public, max-age=120"


class PublicJobPage(BaseModel):
    items: list[JobOut]
    total: int
    page: int
    page_size: int


class PublicStats(BaseModel):
    open_jobs: int
    internships: int
    companies: int
    new_today: int
    sources: int


def public_enabled() -> None:
    if not get_settings().public_jobs:
        raise HTTPException(404, "Sign in to see jobs on this FindIntern.")


@router.get(
    "/jobs",
    dependencies=[Depends(public_enabled), Depends(limit("public_jobs", per_ip=(2000, 3600)))],
)
async def public_jobs(
    response: Response,
    session: SessionDep,
    q: Annotated[str, Query(max_length=100)] = "",
    job_type: Literal["", "internship", "full_time", "part_time", "contract"] = "",
    workplace: Literal["", "remote", "hybrid", "onsite"] = "",
    paid_only: bool = False,
    max_age_days: Annotated[int | None, Query(ge=1, le=365)] = None,
    sort: JobSort = "newest",
    page: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 1,
) -> PublicJobPage:
    stmt = filtered_jobs(
        q,
        job_type=job_type,
        workplace=workplace,
        paid_only=paid_only,
        max_age_days=max_age_days,
    )
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(
        await session.scalars(
            stmt.order_by(*job_order_by(sort)).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
        )
    )
    items = await job_outs(session, rows)
    response.headers["Cache-Control"] = CACHE
    return PublicJobPage(items=items, total=total, page=page, page_size=PAGE_SIZE)


@router.get(
    "/stats",
    dependencies=[Depends(public_enabled), Depends(limit("public_stats", per_ip=(2000, 3600)))],
)
async def public_stats(response: Response, session: SessionDep) -> PublicStats:
    open_roots = filtered_jobs().subquery()
    since = datetime.now(UTC) - timedelta(days=1)
    row = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(open_roots.c.job_type == "internship"),
                func.count(func.distinct(open_roots.c.company_norm)),
                # New internships, to sit beside the internship count on the directory page.
                func.count().filter(
                    open_roots.c.job_type == "internship", open_roots.c.first_seen > since
                ),
                func.count(func.distinct(open_roots.c.source)),
            ).select_from(open_roots)
        )
    ).one()
    response.headers["Cache-Control"] = CACHE
    return PublicStats(open_jobs=row[0], internships=row[1], companies=row[2], new_today=row[3],
                       sources=row[4])  # fmt: skip
