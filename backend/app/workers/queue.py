"""Enqueue background jobs from the API. Tests replace `enqueue` to run nothing."""

from typing import Any

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings

from app.config import get_settings

_pool: ArqRedis | None = None


async def enqueue(function: str, *args: Any) -> None:
    global _pool
    if _pool is None:
        _pool = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
    # One harvest per source at a time: arq drops a job whose id is already queued.
    await _pool.enqueue_job(function, *args, _job_id=f"{function}:{':'.join(map(str, args))}")
