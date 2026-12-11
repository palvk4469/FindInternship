"""How the server's shared AI keys are doing, per provider and day: answers, quota refusals,
other failures, and calls where every provider failed (the only ones a student notices).
Shown on the admin System page, so it's clear which free quota runs out and how often."""

import logging
from datetime import UTC, datetime, timedelta

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import get_settings

log = logging.getLogger(__name__)
_KEEP_SECONDS = 3 * 86_400  # today and yesterday, with room for the day to roll over
OUTCOMES = ("ok", "quota", "busy", "error")

_redis: Redis | None = None
_memory: dict[str, dict[str, int]] = {}  # tests


def _client() -> Redis:
    global _redis
    if _redis is None:
        _redis = Redis.from_url(get_settings().redis_url)
    return _redis


def _day(offset: int = 0) -> str:
    return (datetime.now(UTC) - timedelta(days=offset)).strftime("%Y-%m-%d")


def _key(day: str) -> str:
    return f"fi:ai_usage:{day}"


def reset_for_tests() -> None:
    _memory.clear()


async def record(provider: str, outcome: str) -> None:
    """Count one call. Never raises: counting must not break the call it counts."""
    field, key = f"{provider}:{outcome}", _key(_day())
    if get_settings().env == "test":
        day = _memory.setdefault(key, {})
        day[field] = day.get(field, 0) + 1
        return
    try:
        pipe = _client().pipeline()
        pipe.hincrby(key, field, 1)
        pipe.expire(key, _KEEP_SECONDS, nx=True)
        await pipe.execute()
    except (RedisError, OSError) as exc:
        log.debug("ai usage not counted: %s", exc)


async def summary() -> dict[str, dict[str, dict[str, int]]]:
    """{"today": {"groq": {"ok": 120, "quota": 4, ...}, "all": {"failed": 1}}, "yesterday": ...}"""
    out: dict[str, dict[str, dict[str, int]]] = {}
    for label, offset in (("today", 0), ("yesterday", 1)):
        key = _key(_day(offset))
        raw: dict[str, int] = {}
        if get_settings().env == "test":
            raw = dict(_memory.get(key, {}))
        else:
            try:
                got: dict[bytes, bytes] = await _client().hgetall(key)  # type: ignore[misc]
                raw = {k.decode(): int(v) for k, v in got.items()}
            except (RedisError, OSError):
                raw = {}
        day: dict[str, dict[str, int]] = {}
        for field, count in raw.items():
            provider, _, outcome = field.rpartition(":")
            day.setdefault(provider, {})[outcome] = count
        out[label] = day
    return out
