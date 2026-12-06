"""When companies post internships, month by month.

Recorded as listings are found (one count per new internship that isn't a copy of another
listing), so the history outlives the jobs themselves. After a company has posted in the same
calendar month in two different years, FindIntern can say "usually posts internships in August".
"""

import calendar
from collections import defaultdict
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CompanyOpening, Job

MIN_YEARS = 2


def month_of(when: datetime) -> date:
    return date(when.year, when.month, 1)


async def record(session: AsyncSession, jobs: list[Job], now: datetime) -> int:
    """Count new internships among `jobs` (those first seen at `now`)."""
    counts: dict[tuple[str, date], tuple[str, int]] = {}
    for job in jobs:
        if job.first_seen != now or job.job_type != "internship" or job.duplicate_of is not None:
            continue
        if not job.company_norm:
            continue
        key = (job.company_norm, month_of(job.posted_at or now))
        name, n = counts.get(key, (job.company, 0))
        counts[key] = (name, n + 1)
    for (norm, month), (name, n) in counts.items():
        stmt = insert(CompanyOpening).values(
            company_norm=norm, month=month, company=name[:300], internships=n
        )
        await session.execute(
            stmt.on_conflict_do_update(
                index_elements=["company_norm", "month"],
                set_={"internships": CompanyOpening.internships + n},
            )
        )
    return sum(n for _, n in counts.values())


async def history(session: AsyncSession, company_norms: list[str]) -> dict[str, list[date]]:
    """Months each company posted internships, oldest first."""
    out: dict[str, list[date]] = defaultdict(list)
    if not company_norms:
        return out
    rows = await session.execute(
        select(CompanyOpening.company_norm, CompanyOpening.month)
        .where(CompanyOpening.company_norm.in_(company_norms), CompanyOpening.internships > 0)
        .order_by(CompanyOpening.month)
    )
    for norm, month in rows:
        out[norm].append(month)
    return out


def usually_opens(months: list[date]) -> str:
    """ "August" or "January and August" when that month repeats across years, else ""."""
    years: dict[int, set[int]] = defaultdict(set)
    for m in months:
        years[m.month].add(m.year)
    regular = sorted(month for month, ys in years.items() if len(ys) >= MIN_YEARS)
    names = [calendar.month_name[m] for m in regular]
    if not names:
        return ""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
