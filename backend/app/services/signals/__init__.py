"""Hiring signals: which companies are likely hiring right now, and why.

Two kinds, both from public sources read politely (honest user agent, robots.txt, one request
at a time):
- funding: startup funding headlines from public RSS feeds (headline and link only);
- hiring: posts in Hacker News' monthly "Who is hiring?" thread that suit students, read through
  the public HN Search API (one request for the whole thread).

Signals are not jobs. They're linked to jobs by company name, shown on Hiring now, and become
the "why now" of an outreach email.
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CompanySignal
from app.services.signals.parse import Signal, funding_signal, hn_signal, parse_feed
from app.sources.fetch import HttpFetcher, SourceError
from app.sources.normalize import normalize_company

log = logging.getLogger(__name__)

# Public RSS feeds checked on 2026-12-06: robots.txt allows them, and only headline + link are
# kept (their content signals permit search and reference use, not AI training; we do neither).
FEEDS: dict[str, str] = {
    "inc42": "https://inc42.com/buzz/feed/",
    "yourstory": "https://yourstory.com/feed",
    "techcrunch": "https://techcrunch.com/category/startups/feed/",
}
HN_SEARCH = (
    "https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=5"
)
HN_ITEM = "https://hn.algolia.com/api/v1/items/{id}"
MAX_AGE = timedelta(days=45)  # older news isn't "right now"
KEEP_FOR = timedelta(days=180)


@dataclass
class SignalRun:
    found: int = 0
    new: int = 0
    errors: dict[str, str] | None = None


async def _from_feeds(fetcher: HttpFetcher, now: datetime, errors: dict[str, str]) -> list[Signal]:
    signals: list[Signal] = []
    for source, url in FEEDS.items():
        try:
            items = parse_feed(await fetcher.get_html(url))
        except (SourceError, ValueError) as exc:  # BlockedError is a SourceError: a stop
            errors[source] = str(exc)[:300]
            continue
        signals += [s for item in items if (s := funding_signal(item, source, now))]
    return signals


async def _from_hn(fetcher: HttpFetcher, now: datetime, errors: dict[str, str]) -> list[Signal]:
    try:
        hits = (await fetcher.get_json(HN_SEARCH)).get("hits", [])
        thread = next(h for h in hits if "who is hiring?" in h.get("title", "").lower())
        item = await fetcher.get_json(HN_ITEM.format(id=thread["objectID"]))
    except StopIteration:
        return []
    except (SourceError, AttributeError, KeyError) as exc:
        errors["hn"] = str(exc)[:300]
        return []
    return [s for post in item.get("children", []) if (s := hn_signal(post, now))]


async def save(session: AsyncSession, signals: list[Signal], now: datetime) -> int:
    new = 0
    for s in signals:
        norm = normalize_company(s.company)
        if not norm or s.published_at < now - MAX_AGE:
            continue
        stmt = (
            insert(CompanySignal)
            .values(
                company=s.company,
                company_norm=norm,
                kind=s.kind,
                title=s.title,
                url=s.url,
                source=s.source,
                amount=s.amount,
                details=s.details,
                published_at=s.published_at,
            )  # fmt: skip
            .on_conflict_do_nothing(index_elements=["url"])
            .returning(CompanySignal.id)
        )
        if (await session.execute(stmt)).scalar() is not None:
            new += 1
    await session.commit()
    return new


async def collect(session: AsyncSession, fetcher: HttpFetcher, now: datetime) -> SignalRun:
    errors: dict[str, str] = {}
    signals = await _from_feeds(fetcher, now, errors) + await _from_hn(fetcher, now, errors)
    new = await save(session, signals, now)
    if errors:
        log.warning("signal sources failed: %s", errors)
    return SignalRun(found=len(signals), new=new, errors=errors or None)


async def latest_by_company(
    session: AsyncSession, company_norms: list[str], now: datetime, days: int = 90
) -> dict[str, CompanySignal]:
    """The newest signal for each of these companies, if any in the last `days`."""
    norms = sorted({n for n in company_norms if n})
    if not norms:
        return {}
    newest = (
        select(CompanySignal.company_norm, func.max(CompanySignal.published_at).label("at"))
        .where(CompanySignal.company_norm.in_(norms),
               CompanySignal.published_at > now - timedelta(days=days))
        .group_by(CompanySignal.company_norm)
        .subquery()
    )  # fmt: skip
    rows = await session.scalars(
        select(CompanySignal).join(
            newest,
            (CompanySignal.company_norm == newest.c.company_norm)
            & (CompanySignal.published_at == newest.c.at),
        )
    )
    return {row.company_norm: row for row in rows}
