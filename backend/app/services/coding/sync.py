"""Reading each linked profile, at most once a day, and keeping a daily snapshot for trends."""

import logging
from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import CodingProfile, CodingSnapshot
from app.services.coding import Stats, atcoder, codeforces, leetcode
from app.sources.fetch import HttpFetcher, SourceError

log = logging.getLogger(__name__)

SYNC_EVERY = timedelta(hours=20)
MANUAL_EVERY = timedelta(minutes=10)
PER_RUN = 200


def server_syncs(platform: str) -> bool:
    return platform != "leetcode" or get_settings().leetcode_server_sync


async def apply(session: AsyncSession, profile: CodingProfile, stats: Stats, now: datetime) -> None:
    if stats.handle:
        profile.handle = stats.handle[:60]  # the platform's own spelling
    profile.rating, profile.max_rating = stats.rating, stats.max_rating
    if profile.platform == "leetcode" and stats.rating:
        profile.max_rating = max(profile.max_rating or 0, stats.rating)
    profile.rank, profile.solved_total = stats.rank[:60], stats.solved_total
    profile.solved_by, profile.contests = stats.solved_by, stats.contests
    if stats.tags or profile.platform != "atcoder":
        profile.tags = stats.tags
    profile.last_contest_at = stats.last_contest_at
    profile.activity = stats.activity
    if stats.solved_ids is not None:
        profile.solved_ids = stats.solved_ids
    if stats.cursor is not None:
        profile.cursor = stats.cursor
    profile.synced_at, profile.sync_error = now, ""
    snap = await session.get(CodingSnapshot, (profile.id, now.date()))
    if snap is None:
        session.add(CodingSnapshot(profile_id=profile.id, day=now.date(), rating=stats.rating,
                                   solved_total=stats.solved_total))  # fmt: skip
    else:
        snap.rating, snap.solved_total = stats.rating, stats.solved_total


async def read(fetcher: HttpFetcher, profile: CodingProfile, now: datetime) -> Stats:
    if profile.platform == "codeforces":
        return await codeforces.fetch(fetcher, profile.handle, now)
    if profile.platform == "atcoder":
        return await atcoder.fetch(fetcher, profile, now)
    return await leetcode.fetch(fetcher, profile.handle, now)


async def sync_profile(
    session: AsyncSession, profile: CodingProfile, fetcher: HttpFetcher, now: datetime
) -> None:
    if not server_syncs(profile.platform):
        return
    try:
        await apply(session, profile, await read(fetcher, profile, now), now)
    except SourceError as exc:
        profile.synced_at, profile.sync_error = now, str(exc)[:300]
    await session.commit()


async def sync_due(session: AsyncSession, now: datetime, fetcher: HttpFetcher | None = None) -> int:
    """Hourly: profiles not read in the last 20 hours. One failure doesn't stop the others."""
    rows = list(
        await session.scalars(
            select(CodingProfile)
            .where(or_(CodingProfile.synced_at.is_(None),
                       CodingProfile.synced_at < now - SYNC_EVERY))
            .order_by(CodingProfile.synced_at.nulls_first())
            .limit(PER_RUN)
        )
    )  # fmt: skip
    rows = [p for p in rows if server_syncs(p.platform)]
    if not rows:
        return 0
    own = fetcher is None
    fetcher = fetcher or HttpFetcher(min_interval=codeforces.MIN_INTERVAL)
    done = 0
    try:
        for profile in rows:
            try:
                await sync_profile(session, profile, fetcher, now)
                done += 1
            except Exception:  # noqa: BLE001  (one bad profile must not stop the rest)
                log.exception("coding sync failed for %s", profile.id)
                await session.rollback()
    finally:
        if own:
            await fetcher.__aexit__()
    return done
