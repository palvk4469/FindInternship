"""When all of a student's open jobs were last checked against their current profile.

Most open jobs don't pass a student's filters (location, type, batch), so they have no match row.
Without this, every hourly run would load and filter those thousands of jobs again. With it, a
run only looks at jobs first seen since the last check, and checks everything again once a day
(or at once when the profile changes, since the key includes the profile's hash). Losing it
(Redis down or flushed) only means the next run checks everything.
"""

import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import get_settings

log = logging.getLogger(__name__)

FULL_CHECK_EVERY = timedelta(days=1)
# Listings stored by a harvest that was still running during the last check get looked at again.
SLACK = timedelta(hours=2)


@dataclass
class Checkpoint:
    checked_at: datetime  # jobs first seen before this (minus SLACK) were already checked
    filtered: dict[str, int] = field(default_factory=dict)  # reasons counted so far


def _key(user_id: uuid.UUID, phash: str) -> str:
    return f"findintern:match:checked:{user_id}:{phash}"


class _Memory:
    def __init__(self) -> None:
        self.data: dict[str, tuple[float, str]] = {}

    async def get(self, key: str) -> str | None:
        expires, value = self.data.get(key, (0.0, ""))
        return value if expires > time.monotonic() else None

    async def set(self, key: str, value: str, *, fresh: bool) -> None:
        if fresh or key not in self.data:
            expires = time.monotonic() + FULL_CHECK_EVERY.total_seconds()
        else:
            expires = self.data[key][0]
        self.data[key] = (expires, value)


class _Redis:
    def __init__(self, url: str) -> None:
        self.redis = Redis.from_url(url)

    async def get(self, key: str) -> str | None:
        raw = await self.redis.get(key)
        return raw.decode() if isinstance(raw, bytes) else raw

    async def set(self, key: str, value: str, *, fresh: bool) -> None:
        if fresh:
            await self.redis.set(key, value, ex=int(FULL_CHECK_EVERY.total_seconds()))
        else:
            await self.redis.set(key, value, keepttl=True)


_store: _Memory | _Redis | None = None


def _backend() -> _Memory | _Redis:
    global _store
    if _store is None:
        s = get_settings()
        _store = _Memory() if s.env == "test" else _Redis(s.redis_url)
    return _store


async def load(user_id: uuid.UUID, phash: str) -> Checkpoint | None:
    try:
        raw = await _backend().get(_key(user_id, phash))
    except RedisError as exc:
        log.warning("match checkpoint unavailable (%s); checking every job", exc)
        return None
    if not raw:
        return None
    data = json.loads(raw)
    return Checkpoint(datetime.fromisoformat(data["at"]), dict(data.get("filtered", {})))


async def save(
    user_id: uuid.UUID, phash: str, checked_at: datetime, filtered: dict[str, int], *, fresh: bool
) -> None:
    """`fresh` after a full check: the day until the next full check starts again."""
    value = json.dumps({"at": checked_at.isoformat(), "filtered": filtered})
    try:
        await _backend().set(_key(user_id, phash), value, fresh=fresh)
    except RedisError as exc:
        log.warning("match checkpoint not saved (%s)", exc)
