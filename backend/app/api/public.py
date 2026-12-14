"""What visitors can see before signing up: open jobs (read-only) and a few counts.

Nothing here is personal. Matching, tailoring, alerts and applying need an account.
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import and_, func, or_, select

from app.api.jobs import AskText, JobSort, ask_base, filtered_jobs, job_order_by, job_outs
from app.cache import TTLCache
from app.config import get_settings
from app.deps import SessionDep
from app.ratelimit import limit
from app.schemas.jobs import JobOut, Understood
from app.services.ask import Base, ask
from app.services.search import FRESHER_LEVELS, NOT_EXPERIENCED_LEVELS, JobKind

router = APIRouter(prefix="/public", tags=["public"])

PAGE_SIZE = 20
MAX_PAGE = 25  # the newest 500 jobs; search narrows the rest
CACHE = "public, max-age=120"

# Visitors mostly load the same few views (the default list, its first pages), so answers are kept
# for 30 seconds: a burst of visitors costs the database one query, not hundreds.
_pages: TTLCache["PublicJobPage"] = TTLCache(ttl=30)
_stats: TTLCache["PublicStats"] = TTLCache(ttl=30)


def _cached() -> bool:
    return get_settings().env != "test"


class PublicJobPage(BaseModel):
    items: list[JobOut]
    total: int
    page: int
    page_size: int


class PublicStats(BaseModel):
    open_jobs: int
    internships: int
    fresher_jobs: int
    companies: int
    new_today: int
    sources: int
    experienced_jobs: int = 0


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
    job_type: JobKind = "",
    workplace: Literal["", "remote", "hybrid", "onsite"] = "",
    paid_only: bool = False,
    min_stipend: Annotated[int | None, Query(ge=0, le=10_000_000)] = None,
    max_age_days: Annotated[int | None, Query(ge=1, le=365)] = None,
    location: Annotated[str, Query(max_length=100)] = "",
    max_years: Annotated[int | None, Query(ge=0, le=50)] = None,
    sort: JobSort = "relevance",
    page: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 1,
) -> PublicJobPage:
    response.headers["Cache-Control"] = CACHE
    key = (q.strip().lower(), job_type, workplace, paid_only, min_stipend, max_age_days,
           location.strip().lower(), max_years, sort, page)  # fmt: skip
    if _cached() and (hit := _pages.get(key)) is not None:
        return hit
    stmt = filtered_jobs(
        q,
        job_type=job_type,
        workplace=workplace,
        paid_only=paid_only,
        min_stipend=min_stipend,
        max_age_days=max_age_days,
        location=location,
        max_years=max_years,
    )
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(
        await session.scalars(
            stmt.order_by(*job_order_by(sort, q)).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
        )
    )
    items = await job_outs(session, rows)
    result = PublicJobPage(items=items, total=total, page=page, page_size=PAGE_SIZE)
    if _cached():
        _pages.set(key, result)
    return result


@router.get(
    "/ask",
    dependencies=[Depends(public_enabled), Depends(limit("public_ask", per_ip=(300, 3600)))],
)
async def public_ask(
    text: AskText, session: SessionDep, base: Annotated[Base, Depends(ask_base)]
) -> Understood:
    """The same as `/jobs/ask`, by the rules only: no AI, and no "near me" without a profile."""
    return await ask(session, text, base)


@router.get(
    "/stats",
    dependencies=[Depends(public_enabled), Depends(limit("public_stats", per_ip=(2000, 3600)))],
)
async def public_stats(response: Response, session: SessionDep) -> PublicStats:
    response.headers["Cache-Control"] = CACHE
    if _cached() and (hit := _stats.get("all")) is not None:
        return hit
    open_roots = filtered_jobs().subquery()
    since = datetime.now(UTC) - timedelta(days=1)
    row = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(open_roots.c.job_type == "internship"),
                func.count().filter(
                    open_roots.c.job_type == "full_time", open_roots.c.level.in_(FRESHER_LEVELS)
                ),
                func.count(func.distinct(open_roots.c.company_norm)),
                # New internships and fresher jobs, to sit beside those counts.
                func.count().filter(
                    or_(
                        open_roots.c.job_type == "internship",
                        and_(
                            open_roots.c.job_type == "full_time",
                            open_roots.c.level.in_(FRESHER_LEVELS),
                        ),
                    ),
                    open_roots.c.first_seen > since,
                ),
                func.count(func.distinct(open_roots.c.source)),
                func.count().filter(
                    open_roots.c.job_type == "full_time",
                    open_roots.c.level.not_in(NOT_EXPERIENCED_LEVELS),
                ),
            ).select_from(open_roots)
        )
    ).one()
    stats = PublicStats(open_jobs=row[0], internships=row[1], fresher_jobs=row[2],
                        companies=row[3], new_today=row[4], sources=row[5],
                        experienced_jobs=row[6])  # fmt: skip
    if _cached():
        _stats.set("all", stats)
    return stats


async def warm() -> None:
    """Load the landing page's default list and counts once, right after a start.

    After a deploy Postgres reads those pages from disk, so the first visitor used to wait
    10-18 seconds. This pays that cost before anyone is waiting. It asks exactly what the
    landing page asks (internships, paid, last 30 days), so it fills the same cache entry."""
    from app.db import SessionLocal

    async with SessionLocal() as session:
        await public_stats(Response(), session)
        await public_jobs(
            Response(),
            session,
            q="",
            job_type="internship",
            workplace="",
            paid_only=True,
            min_stipend=None,
            max_age_days=30,
            location="",
            max_years=None,
            sort="relevance",
            page=1,
        )
