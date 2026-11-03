"""Fixed-window rate limits, shared across API processes through Redis.

If Redis is unavailable the limiter allows the request (and logs it): a broken cache must not
lock students out. Tests use the in-memory backend.
"""

import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import HTTPException, Request
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import get_settings

log = logging.getLogger(__name__)


class MemoryBackend:
    def __init__(self) -> None:
        self.hits: dict[str, tuple[int, float]] = {}

    async def incr(self, key: str, window: int) -> tuple[int, int]:
        now = time.monotonic()
        count, reset = self.hits.get(key, (0, now + window))
        if now >= reset:
            count, reset = 0, now + window
        count += 1
        self.hits[key] = (count, reset)
        return count, max(1, int(reset - now))


class RedisBackend:
    def __init__(self, url: str) -> None:
        self.redis = Redis.from_url(url)

    async def incr(self, key: str, window: int) -> tuple[int, int]:
        pipe = self.redis.pipeline()
        pipe.incr(key)
        pipe.expire(key, window, nx=True)
        pipe.ttl(key)
        count, _, ttl = await pipe.execute()
        return int(count), max(1, int(ttl))


_backend: MemoryBackend | RedisBackend | None = None


def backend() -> MemoryBackend | RedisBackend:
    global _backend
    if _backend is None:
        settings = get_settings()
        _backend = MemoryBackend() if settings.env == "test" else RedisBackend(settings.redis_url)
    return _backend


def reset_for_tests() -> None:
    global _backend
    _backend = MemoryBackend()


def client_ip(request: Request) -> str:
    if get_settings().trust_proxy:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def check(key: str, limit: int, window: int) -> None:
    try:
        count, retry_after = await backend().incr(f"rl:{key}", window)
    except (RedisError, OSError) as exc:
        log.warning("rate limiter unavailable, allowing request: %s", exc)
        return
    if count > limit:
        minutes = (retry_after + 59) // 60
        wait = (
            f"{minutes} minute{'s' if minutes != 1 else ''}"
            if retry_after >= 60
            else f"{retry_after} seconds"
        )
        raise HTTPException(
            429,
            f"Too many attempts. Try again in {wait}.",
            headers={"Retry-After": str(retry_after)},
        )


def limit(
    name: str, per_ip: tuple[int, int] | None = None, per_user: tuple[int, int] | None = None,
    per_email: tuple[int, int] | None = None,
) -> Callable[[Request], Awaitable[None]]:  # fmt: skip
    """Dependency enforcing (count, seconds) limits per client IP, signed-in user and/or the
    `email` field of the JSON body."""

    async def dependency(request: Request) -> None:
        if per_ip:
            await check(f"{name}:ip:{client_ip(request)}", *per_ip)
        if per_email:
            email = ""
            try:
                body: Any = await request.json()
                email = str(body.get("email", "")).strip().lower() if isinstance(body, dict) else ""
            except ValueError:
                pass
            if email:
                await check(f"{name}:email:{email}", *per_email)
        if per_user:
            from app.security import SESSION_COOKIE, decode_session_token

            token = request.cookies.get(SESSION_COOKIE) or request.headers.get("authorization", "")
            payload = decode_session_token(token) if token and "." in token else None
            who = payload.get("sub") if payload else token[-16:] if token else client_ip(request)
            await check(f"{name}:user:{who}", *per_user)

    return dependency
