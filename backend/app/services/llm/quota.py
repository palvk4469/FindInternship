"""Per-user daily quota for the server's shared AI key.

Students who add their own free Gemini key (or run Ollama) bypass this completely. Non-AI parts
of FindIntern (browsing jobs, tracker, Practice, Referrals) never consume this quota.
"""

import logging
import uuid
from datetime import UTC, datetime

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import get_settings
from app.services.llm.base import LLMQuotaError

log = logging.getLogger(__name__)
_DAY_TTL = 93_600  # 26 hours so midnight UTC rollover doesn't leave stale keys


class _MemoryQuota:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    async def get(self, key: str) -> int:
        return self.counts.get(key, 0)

    async def incr(self, key: str) -> int:
        nxt = self.counts.get(key, 0) + 1
        self.counts[key] = nxt
        return nxt


class _RedisQuota:
    def __init__(self, url: str) -> None:
        self.redis = Redis.from_url(url)

    async def get(self, key: str) -> int:
        val = await self.redis.get(key)
        return int(val) if val is not None else 0

    async def incr(self, key: str) -> int:
        pipe = self.redis.pipeline()
        pipe.incr(key)
        pipe.expire(key, _DAY_TTL, nx=True)
        count, _ = await pipe.execute()
        return int(count)


_store: _MemoryQuota | _RedisQuota | None = None


def _backend() -> _MemoryQuota | _RedisQuota:
    global _store
    if _store is None:
        s = get_settings()
        _store = _MemoryQuota() if s.env == "test" else _RedisQuota(s.redis_url)
    return _store


def reset_for_tests() -> None:
    global _store
    _store = _MemoryQuota()


def _key(user_id: uuid.UUID) -> str:
    day = datetime.now(UTC).strftime("%Y-%m-%d")
    return f"fi:ai_quota:{user_id}:{day}"


def quota_message(limit: int) -> str:
    return (
        f"You've used today's free shared AI allowance ({limit} calls). "
        "Add your own free Gemini key in Settings for unlimited AI—it takes 2 minutes."
    )


async def used_today(user_id: uuid.UUID) -> int:
    try:
        return await _backend().get(_key(user_id))
    except (RedisError, OSError) as exc:
        log.warning("ai quota store unavailable (get): %s", exc)
        return 0


async def ensure_shared_quota(user_id: uuid.UUID) -> None:
    """Raise LLMQuotaError if the user has already reached today's shared AI limit."""
    limit = get_settings().shared_ai_daily_limit
    if limit <= 0:
        return
    if await used_today(user_id) >= limit:
        raise LLMQuotaError(quota_message(limit))


async def consume_shared_quota(user_id: uuid.UUID) -> tuple[int, int]:
    limit = get_settings().shared_ai_daily_limit
    if limit <= 0:
        return 0, 0
    key = _key(user_id)
    try:
        current = await _backend().get(key)
        if current >= limit:
            raise LLMQuotaError(quota_message(limit))
        used = await _backend().incr(key)
    except LLMQuotaError:
        raise
    except (RedisError, OSError) as exc:
        log.warning("ai quota store unavailable (incr): %s", exc)
        return 0, limit
    if used > limit:
        raise LLMQuotaError(quota_message(limit))
    return used, limit
