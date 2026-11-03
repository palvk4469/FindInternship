"""Internshala public listing pages.

Only the listing cards on category pages are read. Detail, search and query-string URLs are
disallowed by Internshala's robots.txt and are never fetched. Applying needs the student's
own Internshala account, so FindIntern only prepares these applications.
"""

import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

from selectolax.lexbor import LexborHTMLParser, LexborNode

from app.sources.base import HarvestContext, RawJob, Source
from app.sources.fetch import SourceError
from app.sources.normalize import parse_duration_months

BASE = "https://internshala.com"
DEFAULT_PATHS = (
    "/internships/computer-science-internship/",
    "/internships/web-development-internship/",
    "/internships/data-science-internship/",
    "/internships/work-from-home-internships/",
    "/fresher-jobs/",
)


def _text(node: LexborNode | None) -> str:
    return " ".join(node.text(separator=" ").split()) if node else ""


def posted_from(label: str, now: datetime) -> datetime | None:
    """'Just now', 'Few hours ago', '3 days ago', '2 weeks ago', '1 month ago'."""
    low = label.lower()
    if "just now" in low or "hour" in low or "today" in low:
        return now
    m = re.search(r"(\d+)\s*(day|week|month)", low)
    if not m:
        return None
    n = int(m.group(1))
    return now - {"day": timedelta(days=n), "week": timedelta(weeks=n),
                  "month": timedelta(days=30 * n)}[m.group(2)]  # fmt: skip


def parse_listing(html: str, now: datetime | None = None) -> list[RawJob]:
    now = now or datetime.now(UTC)
    tree = LexborHTMLParser(html)
    jobs = []
    for card in tree.css("div.individual_internship[internshipid]"):
        attrs = card.attributes
        href = attrs.get("data-href") or ""
        title = _text(card.css_first("a.job-title-href"))
        company = _text(card.css_first("p.company-name"))
        if not (href and title and company):
            continue
        location = _text(card.css_first(".locations"))
        wfh = "work from home" in location.lower() or "/work-from-home" in href
        workplace = "hybrid" if "(hybrid)" in location.lower() else "remote" if wfh else ""
        location = re.sub(r"\(hybrid\)", "", location, flags=re.I).strip() or (
            "Hybrid" if workplace == "hybrid" else "Work from home" if wfh else ""
        )
        stipend = _text(card.css_first("span.stipend")) or _text(card.css_first("span.mobile"))
        duration = next(
            (_text(item) for item in card.css(".row-1-item")
             if item.css_first("i.ic-16-calendar")), "",
        )  # fmt: skip
        status = card.css_first(".color-labels [class^=status-] span")
        kind = attrs.get("employment_type") or "internship"
        url = BASE + href
        jobs.append(
            RawJob(
                external_id=attrs.get("internshipid") or href,
                url=url,
                apply_url=url,
                company=company,
                role=title,
                location=location,
                workplace=workplace,
                job_type="internship" if kind == "internship" else "full_time",
                stipend_text=stipend,
                duration_months=parse_duration_months(duration),
                skills=[_text(s) for s in card.css(".job_skill")],
                description=_text(card.css_first(".about_job .text")),
                posted_at=posted_from(_text(status), now) if status else None,
            )
        )
    return jobs


class Internshala(Source):
    name = "internshala"
    display_name = "Internshala"
    homepage = BASE
    apply_capability = "prepare"
    complete_listing = False
    run_every = timedelta(hours=12)
    min_interval = 5.0
    terms_note = (
        "Public category pages only, as allowed by robots.txt. You apply with your own "
        "Internshala account; FindIntern never submits there."
    )

    def __init__(self, paths: tuple[str, ...] = DEFAULT_PATHS) -> None:
        self.paths = paths

    async def discover(self, ctx: HarvestContext) -> AsyncIterator[RawJob]:
        total = 0
        for path in self.paths:
            for job in parse_listing(await ctx.fetcher.get_html(BASE + path)):
                total += 1
                yield job
        if total == 0:
            raise SourceError("No listings found; Internshala's layout may have changed.")
