from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text

from app import __version__
from app.config import get_settings
from app.db import SessionLocal

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Liveness: the process is up."""
    return {"status": "ok", "version": __version__}


async def dependency_status() -> dict[str, str]:
    checks = {}
    try:
        async with SessionLocal() as session:
            await session.execute(text("select 1"))
        checks["database"] = "ok"
    except Exception as exc:  # noqa: BLE001  (report, don't crash the probe)
        checks["database"] = f"error: {type(exc).__name__}"
    if get_settings().env != "test":
        try:
            redis = Redis.from_url(get_settings().redis_url)
            await redis.ping()
            await redis.aclose()
            checks["redis"] = "ok"
        except Exception as exc:  # noqa: BLE001
            checks["redis"] = f"error: {type(exc).__name__}"
    return checks


@router.get("/health/ready")
async def ready() -> JSONResponse:
    """Readiness: the database and queue are reachable."""
    checks = await dependency_status()
    ok = all(v == "ok" for v in checks.values())
    return JSONResponse({"status": "ok" if ok else "degraded", **checks}, 200 if ok else 503)


@router.get("/meta")
async def meta(response: Response) -> dict[str, str]:
    """Public facts about this copy, so one web build serves self-hosted and hosted alike."""
    response.headers["Cache-Control"] = "public, max-age=60"
    return {"operator_contact": get_settings().operator_contact}
