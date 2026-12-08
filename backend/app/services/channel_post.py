"""A ready-to-paste post of the day's best new internships, for a WhatsApp channel or a
student group. WhatsApp has no free API for channels, so an admin copies it in by hand.

Picks paid internships in India first seen or posted in the last two days, one per company,
with known stipends first. Listings with a scam or quality flag are left out."""

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.jobs import filtered_jobs, listing_timestamp
from app.models import Job
from app.services.alerts import pay_text
from app.services.discovery import INDIA

POST_SIZE = 10
CANDIDATES = 400


def _in_india(job: Job) -> bool:
    return job.source == "internshala" or bool(INDIA.search(job.location or ""))


async def pick(session: AsyncSession, size: int = POST_SIZE) -> list[Job]:
    stmt = filtered_jobs(job_type="internship", paid_only=True, max_age_days=2)
    rows = await session.scalars(stmt.order_by(listing_timestamp().desc()).limit(CANDIDATES))
    picked: list[Job] = []
    companies: set[str] = set()
    for job in rows:
        if job.flags or not _in_india(job) or job.company_norm in companies:
            continue
        companies.add(job.company_norm)
        picked.append(job)
    # Known stipends first, by the pay that's guaranteed (the bottom of a range: "₹2,500 -
    # 55,000" is a ₹2,500 internship); the rest keep their newest-first order.
    picked.sort(key=lambda j: (j.stipend_min is None, -(j.stipend_min or 0)))
    return picked[:size]


def _place(job: Job) -> str:
    """Remote, or the first two places of a long list: "Pune, Mumbai +10 more"."""
    if job.workplace == "remote":
        return "Remote"
    places = [p.strip() for p in (job.location or "").split(",") if p.strip()]
    if len(places) <= 2:
        return ", ".join(places) or "India"
    return f"{', '.join(places[:2])} +{len(places) - 2} more"


def render(jobs: list[Job], site: str, now: datetime | None = None) -> str:
    """WhatsApp formatting: *bold*, one blank line between roles, plain links."""
    today = (now or datetime.now(UTC)).strftime("%-d %b")
    out = [f"*Fresh paid internships · {today}*", ""]
    for n, job in enumerate(jobs, 1):
        details = " · ".join(p for p in (_place(job), pay_text(job)) if p)
        out += [f"{n}. *{job.role}* · {job.company}", f"   {details}", f"   {job.url}", ""]
    out.append(
        f"Want the ones that fit *your* resume, with the cover letter written for you? "
        f"Free, no card: {site}"
    )
    return "\n".join(out)


async def channel_post(session: AsyncSession, site: str) -> dict[str, object]:
    jobs = await pick(session)
    return {"text": render(jobs, site) if jobs else "", "count": len(jobs)}
