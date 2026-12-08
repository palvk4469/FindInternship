"""Enqueue background jobs from the API. Tests replace `enqueue` to run nothing."""

from typing import Any

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings

from app.config import get_settings

_pool: ArqRedis | None = None


async def enqueue(function: str, *args: Any, retry: int = 0) -> None:
    """`retry` > 0 runs the job again: arq drops a job whose id is queued, or whose result it
    still keeps (an hour), so a retry needs an id of its own."""
    global _pool
    if _pool is None:
        _pool = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
    # One harvest per source at a time: arq drops a job whose id is already queued.
    job_id = f"{function}:{':'.join(map(str, args))}" + (f":retry{retry}" if retry else "")
    await _pool.enqueue_job(function, *args, _job_id=job_id)
