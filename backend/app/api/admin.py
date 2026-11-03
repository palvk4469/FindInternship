"""Admin-only system overview: is everything running, and what's failing?"""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter
from redis.asyncio import Redis
from sqlalchemy import func, select

from app.api.health import dependency_status
from app.config import get_settings
from app.deps import AdminUser, SessionDep
from app.models import Application, EmailLog, HarvestRun, Job, User

router = APIRouter(prefix="/admin", tags=["admin"])
HEARTBEAT_KEY = "findintern:worker:heartbeat"


async def worker_status() -> dict[str, Any]:
    if get_settings().env == "test":
        return {"heartbeat": None, "queued": 0}
    try:
        redis = Redis.from_url(get_settings().redis_url)
        beat = await redis.get(HEARTBEAT_KEY)
        queued = await redis.zcard("arq:queue")
        await redis.aclose()
    except Exception:  # noqa: BLE001
        return {"heartbeat": None, "queued": None}
    return {"heartbeat": beat.decode() if beat else None, "queued": queued}


@router.get("/system")
async def system(user: AdminUser, session: SessionDep) -> dict[str, Any]:
    day_ago = datetime.now(UTC) - timedelta(days=1)
    by_status = dict(
        (await session.execute(
            select(Application.status, func.count()).group_by(Application.status)
        )).all()
    )  # fmt: skip
    email_failures = await session.scalar(
        select(func.count()).where(EmailLog.status == "failed", EmailLog.created_at > day_ago)
    )
    runs = await session.scalars(
        select(HarvestRun).order_by(HarvestRun.started_at.desc()).limit(10)
    )
    return {
        "services": await dependency_status(),
        "worker": await worker_status(),
        "users": await session.scalar(select(func.count()).select_from(User)),
        "open_jobs": await session.scalar(select(func.count()).where(Job.status == "open")),
        "applications": by_status,
        "email_failures_24h": email_failures,
        "recent_harvests": [
            {
                "source": r.source,
                "status": r.status,
                "found": r.found,
                "new": r.new,
                "at": r.started_at.isoformat(),
                "error": r.error[:200],
            }
            for r in runs
        ],  # fmt: skip
    }
