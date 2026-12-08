"""Hiring now: companies with a recent public hiring signal, and what FindIntern has for each."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.public import CACHE, public_enabled
from app.deps import SessionDep, VerifiedUser
from app.models import CompanyBoard, CompanySignal, Job, Watch
from app.ratelimit import limit
from app.schemas.jobs import SignalBrief
from app.services.contacts import counts as contact_counts
from app.services.search import FRESHER_LEVELS
from app.sources.normalize import normalize_company

router = APIRouter(tags=["signals"])

MAX_COMPANIES = 100
Kind = Literal["", "funding", "hiring"]


class HiringCompany(BaseModel):
    company: str
    company_norm: str
    signal: SignalBrief  # the newest
    signals: int  # how many in the period
    student_friendly: bool  # a hiring post that mentions interns or junior roles
    open_jobs: int
    internships: int
    fresher_jobs: int = 0  # full-time jobs a new graduate can get
    tracked: bool  # FindIntern checks this company's jobs (a board, or jobs found before)
    contacts: int = 0  # hiring addresses the company published
    followed: bool = False


async def hiring_now(
    session: SessionDep, *, days: int, kind: str, now: datetime
) -> list[HiringCompany]:
    stmt = select(CompanySignal).where(CompanySignal.published_at > now - timedelta(days=days))
    if kind:
        stmt = stmt.where(CompanySignal.kind == kind)
    rows = list(await session.scalars(stmt.order_by(CompanySignal.published_at.desc()).limit(600)))
    newest: dict[str, CompanySignal] = {}
    count: dict[str, int] = {}
    student: dict[str, bool] = {}
    for row in rows:
        newest.setdefault(row.company_norm, row)
        count[row.company_norm] = count.get(row.company_norm, 0) + 1
        student[row.company_norm] = student.get(row.company_norm, False) or bool(
            (row.details or {}).get("student")
        )
    norms = list(newest)[:MAX_COMPANIES]
    jobs: dict[str, tuple[int, int, int]] = {}
    seen: set[str] = set()
    if norms:
        for norm, total, interns, fresher in await session.execute(
            select(Job.company_norm, func.count(),
                   func.count().filter(Job.job_type == "internship"),
                   func.count().filter(Job.job_type == "full_time",
                                       Job.level.in_(FRESHER_LEVELS)))
            .where(Job.company_norm.in_(norms), Job.status == "open", Job.duplicate_of.is_(None))
            .group_by(Job.company_norm)
        ):  # fmt: skip
            jobs[norm] = (total, interns, fresher)
        seen = set(
            await session.scalars(
                select(Job.company_norm).where(Job.company_norm.in_(norms)).distinct()
            )
        )
    boards = {normalize_company(c) for c in await session.scalars(select(CompanyBoard.company))}
    published = await contact_counts(session, norms)
    out = [
        HiringCompany(
            company=newest[n].company, company_norm=n,
            signal=SignalBrief.model_validate(newest[n]), signals=count[n],
            student_friendly=student[n], open_jobs=jobs.get(n, (0, 0, 0))[0],
            internships=jobs.get(n, (0, 0, 0))[1], fresher_jobs=jobs.get(n, (0, 0, 0))[2],
            tracked=n in boards or n in seen,
            contacts=published.get(n, 0),
        )
        for n in norms
    ]  # fmt: skip
    # Companies with roles a student can get, then student-friendly posts, then the freshest.
    return sorted(
        out,
        key=lambda c: (
            c.internships + c.fresher_jobs == 0,
            not c.student_friendly,
            -c.signal.published_at.timestamp(),
        ),
    )


@router.get("/signals")
async def list_signals(
    user: VerifiedUser,
    session: SessionDep,
    days: Annotated[int, Query(ge=1, le=90)] = 30,
    kind: Kind = "",
) -> list[HiringCompany]:
    companies = await hiring_now(session, days=days, kind=kind, now=datetime.now(UTC))
    followed = set(
        await session.scalars(select(Watch.company_norm).where(Watch.user_id == user.id))
    )
    for c in companies:
        c.followed = c.company_norm in followed
    return companies


@router.get(
    "/public/signals",
    dependencies=[Depends(public_enabled), Depends(limit("public_signals", per_ip=(120, 3600)))],
)
async def public_signals(
    response: Response,
    session: SessionDep,
    days: Annotated[int, Query(ge=1, le=90)] = 30,
    kind: Kind = "",
) -> list[HiringCompany]:
    response.headers["Cache-Control"] = CACHE
    return await hiring_now(session, days=days, kind=kind, now=datetime.now(UTC))
