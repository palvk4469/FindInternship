"""Admin-only system overview: is everything running, and what's failing?"""

import time
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter
from redis.asyncio import Redis
from sqlalchemy import func, select

from app.api.health import dependency_status
from app.config import get_settings
from app.deps import AdminUser, SessionDep
from app.metrics import metrics
from app.models import Application, EmailLog, HarvestRun, Job, Match, User
from app.services import insights as insights_service
from app.services.channel_post import channel_post
from app.services.llm import usage as ai_usage

router = APIRouter(prefix="/admin", tags=["admin"])
HEARTBEAT_KEY = "findintern:worker:heartbeat"
OFFLOAD_HEARTBEAT_KEY = "findintern:worker:offload:heartbeat"
OFFLOAD_QUEUE = "findintern:offload"


async def worker_status() -> dict[str, Any]:
    if get_settings().env == "test":
        return {"heartbeat": None, "queued": 0, "offload_heartbeat": None, "offload_queued": 0}
    try:
        redis = Redis.from_url(get_settings().redis_url)
        beat, offload_beat = await redis.mget(HEARTBEAT_KEY, OFFLOAD_HEARTBEAT_KEY)
        queued = await redis.zcard("arq:queue")
        offload_queued = await redis.zcard(OFFLOAD_QUEUE)
        await redis.aclose()
    except Exception:  # noqa: BLE001
        return {
            "heartbeat": None,
            "queued": None,
            "offload_heartbeat": None,
            "offload_queued": None,
        }
    return {
        "heartbeat": beat.decode() if beat else None,
        "queued": queued,
        "offload_heartbeat": offload_beat.decode() if offload_beat else None,
        "offload_queued": offload_queued,
    }


async def usage_metrics(session: SessionDep) -> dict[str, Any]:
    """Whether students are actually using this, not just signing up."""
    now = datetime.now(UTC)
    week_ago = now - timedelta(days=7)
    verified = await session.scalar(select(func.count()).where(User.verified_at.is_not(None))) or 0
    active = await session.scalar(select(func.count()).where(User.last_seen_at > week_ago)) or 0
    first_application = dict(
        (
            await session.execute(
                select(Application.user_id, func.min(Application.created_at)).group_by(
                    Application.user_id
                )
            )
        ).all()
    )
    created = dict((await session.execute(select(User.id, User.created_at))).all())
    hours = sorted(
        (first_application[uid] - created[uid]).total_seconds() / 3600
        for uid in first_application
        if uid in created
    )
    submitted = (
        await session.scalar(
            select(func.count()).where(Application.status.in_(("submitted", "replied")))
        )
        or 0
    )
    feedback = dict(
        (
            await session.execute(
                select(Match.feedback, func.count())
                .where(Match.feedback != "")
                .group_by(Match.feedback)
            )
        ).all()
    )
    return {
        "verified_users": verified,
        "active_last_7_days": active,
        "students_with_an_application": len(hours),
        "applications_submitted": submitted,
        "median_hours_to_first_application": round(hours[len(hours) // 2], 1) if hours else None,
        "match_feedback": {
            "useful": feedback.get("useful", 0),
            "not_useful": feedback.get("not_useful", 0),
        },
    }


_SYSTEM_CACHE_TTL = 10.0
_system_cache: tuple[float, dict[str, Any]] | None = None


@router.get("/system")
async def system(user: AdminUser, session: SessionDep) -> dict[str, Any]:
    global _system_cache
    now_mono = time.monotonic()
    if (
        get_settings().env != "test"
        and _system_cache is not None
        and now_mono - _system_cache[0] < _SYSTEM_CACHE_TTL
    ):
        cached = dict(_system_cache[1])
        cached["http"] = metrics.snapshot()
        return cached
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
    payload = {
        "metrics": await usage_metrics(session),
        "http": metrics.snapshot(),
        "services": await dependency_status(),
        "worker": await worker_status(),
        "users": await session.scalar(select(func.count()).select_from(User)),
        "open_jobs": await session.scalar(select(func.count()).where(Job.status == "open")),
        "applications": by_status,
        "email_failures_24h": email_failures,
        "ai_usage": await ai_usage.summary(),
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
    if get_settings().env != "test":
        _system_cache = (now_mono, payload)
    return payload


@router.get("/insights")
async def insights(user: AdminUser, session: SessionDep) -> dict[str, Any]:
    """Students, the onboarding funnel, what FindIntern helped with, outcomes, job supply and
    what's failing, in one call for the admin's Insights page."""
    return await insights_service.compute(session)


@router.get("/channel-post")
async def whatsapp_post(user: AdminUser, session: SessionDep) -> dict[str, object]:
    """Today's best new internships as a ready-to-paste WhatsApp channel post."""
    return await channel_post(session, get_settings().app_url)
