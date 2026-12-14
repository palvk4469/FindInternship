import asyncio
import contextlib
import hmac
import logging
import re
import secrets
import time
from collections.abc import AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from sqlalchemy import func, select
from starlette.middleware.base import RequestResponseEndpoint

from app import __version__
from app.api import (
    account,
    admin,
    applications,
    auth,
    check,
    coding,
    contacts,
    extension,
    feedback,
    health,
    jobs,
    matches,
    outcomes,
    outreach,
    prep,
    profile,
    programs,
    public,
    referrals,
    resumes,
    reviews,
    settings,
    signals,
    sources,
    suggestions,
    tools,
    try_it,
    watches,
)
from app.api import paths as paths_api
from app.api import public as public_api
from app.config import get_settings
from app.deps import SessionDep
from app.logging_setup import configure, request_id
from app.metrics import metrics
from app.models import Application, Job, User

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-site",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}
_REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
log = logging.getLogger("findintern.http")


def _content_length(request: Request) -> int:
    value = request.headers.get("content-length", "")
    return int(value) if value.isdigit() else 0


async def _warm_up() -> None:
    try:
        started = time.monotonic()
        await public_api.warm()
        log.info("warm-up done in %.1fs", time.monotonic() - started)
    except Exception:  # a cold first page is slow, not broken
        log.warning("warm-up failed", exc_info=True)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Only in production: tests and local runs don't need the extra queries.
    task = asyncio.create_task(_warm_up()) if get_settings().env == "prod" else None
    yield
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def create_app() -> FastAPI:
    config = get_settings()
    configure()
    app = FastAPI(
        lifespan=lifespan,
        title="FindIntern API",
        version=__version__,
        docs_url=None if config.env == "prod" else "/docs",
        openapi_url=None if config.env == "prod" else "/openapi.json",
        redoc_url=None,
    )
    allowed_origins = {config.app_url.rstrip("/"), *(o.rstrip("/") for o in config.cors_origins)}

    @app.middleware("http")
    async def guard(request: Request, call_next: RequestResponseEndpoint) -> Response:
        supplied = request.headers.get("x-request-id", "")
        rid = supplied if _REQUEST_ID.fullmatch(supplied) else secrets.token_hex(8)
        request_id.set(rid)
        started = time.perf_counter()
        # Defence in depth on top of SameSite=Lax cookies: browsers always send Origin on
        # cross-site writes, so reject writes coming from pages we don't serve. Requests with
        # a personal access token (browser extension routes only) never use cookies.
        origin = request.headers.get("origin")
        token_route = request.url.path.startswith("/api/extension/")
        metrics_skip = request.url.path in ("/api/health", "/metrics")
        if not metrics_skip:
            metrics.enter()
        status_code = 500
        try:
            if (
                request.method not in SAFE_METHODS
                and origin
                and origin not in allowed_origins
                and not token_route
            ):
                response: Response = JSONResponse({"detail": "Cross-origin request blocked"}, 403)
            elif _content_length(request) > config.max_request_bytes:
                response = JSONResponse({"detail": "That upload is too large."}, 413)
            else:
                response = await call_next(request)
            status_code = response.status_code
        finally:
            if not metrics_skip:
                route = request.scope.get("route")
                raw_route = getattr(route, "path", None)
                if raw_route:
                    route_path = (
                        f"/api{raw_route}"
                        if request.url.path.startswith("/api/")
                        and not str(raw_route).startswith("/api/")
                        else str(raw_route)
                    )
                else:
                    route_path = "unmatched"
                metrics.leave(
                    request.method,
                    route_path,
                    status_code,
                    (time.perf_counter() - started) * 1000,
                )
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if request.url.path.startswith("/api/") and "cache-control" not in response.headers:
            response.headers["Cache-Control"] = "no-store"  # every API response is private
        response.headers["X-Request-ID"] = rid
        if request.url.path != "/api/health":
            log.info(
                "%s %s %s", request.method, request.url.path, response.status_code,
                extra={"method": request.method, "path": request.url.path,
                       "status": response.status_code,
                       "duration_ms": round((time.perf_counter() - started) * 1000, 1)},
            )  # fmt: skip
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(allowed_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    for module in (
        health, auth, profile, resumes, reviews, settings, account, jobs, sources, matches,
        applications, admin, extension, check, programs, watches, suggestions, public,
        try_it, signals, contacts, outreach, outcomes, prep, referrals, coding,
        feedback,
    ):  # fmt: skip
        app.include_router(module.router, prefix="/api")
    app.include_router(tools.router, prefix="/api")
    app.include_router(paths_api.router, prefix="/api")

    @app.get("/metrics", include_in_schema=False)
    async def prometheus_metrics(request: Request, session: SessionDep) -> PlainTextResponse:
        # Mounted at root /metrics (not /api/metrics) so Next.js never proxies public visitors here.
        token = get_settings().metrics_token
        if token:
            auth_header = request.headers.get("authorization", "")
            scheme, _, value = auth_header.partition(" ")
            if scheme.lower() != "bearer" or not hmac.compare_digest(value, token):
                raise HTTPException(401, "Invalid metrics token.")
        services = await health.dependency_status()
        worker = await admin.worker_status()
        users = open_jobs = submitted = 0
        try:
            users = int(await session.scalar(select(func.count()).select_from(User)) or 0)
            open_jobs = int(
                await session.scalar(select(func.count()).where(Job.status == "open")) or 0
            )
            submitted = int(
                await session.scalar(select(func.count()).where(Application.status == "submitted"))
                or 0
            )
        except Exception:  # noqa: BLE001
            log.debug("prometheus DB count failed", exc_info=True)
        body = metrics.render_prometheus(
            services=services,
            worker=worker,
            users=users,
            open_jobs=open_jobs,
            submitted=submitted,
        )
        return PlainTextResponse(body, media_type="text/plain; version=0.0.4; charset=utf-8")

    return app


app = create_app()
