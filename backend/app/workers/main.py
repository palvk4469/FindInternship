"""arq worker entrypoint: `arq app.workers.main.WorkerSettings`."""

import asyncio
import contextlib
import functools
import logging
import uuid
from collections.abc import Callable, Coroutine
from datetime import UTC, datetime, timedelta
from typing import Any

from arq import Retry, cron
from arq.connections import ArqRedis, RedisSettings
from arq.constants import default_queue_name
from sqlalchemy import select, update

from app.api.admin import HEARTBEAT_KEY, OFFLOAD_HEARTBEAT_KEY, OFFLOAD_QUEUE
from app.config import get_settings
from app.db import SessionLocal
from app.models import CodingProfile, HarvestRun, Preferences, SourceState, User, UserSettings
from app.services import copilot, discovery, replies, telegram
from app.services.alerts import send_alerts
from app.services.applying.auto import auto_apply
from app.services.applying.digest import send_due_digests
from app.services.applying.dispatch import dispatch_due
from app.services.applying.service import predraft
from app.services.coding import codeforces
from app.services.coding import sync as coding_sync
from app.services.contacts import collect as collect_contacts
from app.services.harvest import is_due, run_source, sweep_stale_jobs
from app.services.llm import get_matching_llm
from app.services.matching.engine import run_matching
from app.services.outreach import dispatch_due as dispatch_outreach
from app.services.outreach import followup
from app.services.reminders import send_program_reminders
from app.services.retention import purge
from app.services.signals import collect as collect_signals
from app.sources import SOURCES
from app.sources.fetch import HttpFetcher

log = logging.getLogger(__name__)


TELEGRAM_OFFSET_KEY = "findintern:telegram:offset"


# Heavy jobs (harvests, matching everyone, reading forms in a browser) run one at a time, so a
# small server keeps its memory and the other worker slots stay free for students' own quick jobs
# (their matches, a Codeforces sync, emails). A heavy job that finds another running doesn't
# wait in a slot: it comes back later.
HEAVY_RETRY_SECONDS = 30
_heavy_running = False


def heavy[**P, R](
    fn: Callable[P, Coroutine[Any, Any, R]],
) -> Callable[P, Coroutine[Any, Any, R]]:
    @functools.wraps(fn)
    async def run(*args: P.args, **kwargs: P.kwargs) -> R:
        global _heavy_running
        if _heavy_running:
            raise Retry(defer=HEAVY_RETRY_SECONDS)
        _heavy_running = True
        try:
            return await fn(*args, **kwargs)
        finally:
            _heavy_running = False

    setattr(run, "heavy", True)  # noqa: B010 (copied by functools.wraps onto outer wrappers)
    return run


# A second machine (WORKER_ROLE=offload) can take jobs that need no uploaded files and move little
# data: harvests, board mining, hiring signals, reading students' inboxes for replies and coding
# profiles. Matching stays here: it reads every open job, which is about five times slower across
# the tunnel, and it can auto-apply with students' files. It says it's
# online through a heartbeat; while the heartbeat is fresh, the main worker passes those jobs to
# its queue instead of running them. When it goes quiet, the main worker runs them itself.
OFFLOAD_BEAT_SECONDS = 30
OFFLOAD_BEAT_TTL = 90


def offloadable(
    fn: Callable[..., Coroutine[Any, Any, Any]],
) -> Callable[..., Coroutine[Any, Any, Any]]:
    @functools.wraps(fn)
    async def run(ctx: dict[str, Any], *args: Any) -> Any:
        redis: ArqRedis | None = ctx.get("redis")
        offload_online = redis is not None and await redis.exists(OFFLOAD_HEARTBEAT_KEY)
        if get_settings().worker_role == "main" and offload_online:
            assert redis is not None
            await redis.enqueue_job(
                fn.__name__,
                *args,
                _job_id=f"offload:{fn.__name__}:{':'.join(map(str, args))}",
                _queue_name=OFFLOAD_QUEUE,
            )
            return "offloaded"
        if get_settings().worker_role == "main" and get_settings().offload_only:
            # The site comes first: this waits for the offload worker (the next scheduled run
            # after it is back), rather than slowing the main server down.
            log.info("%s waits for the offload worker, which is offline", fn.__name__)
            return "waiting for the offload worker"
        return await fn(ctx, *args)

    return run


async def _after_new_jobs(ctx: dict[str, Any]) -> None:
    """Score new jobs for everyone. Matching runs on the main server (see above), so an offload
    worker hands it back to the main queue."""
    if get_settings().worker_role == "offload":
        redis: ArqRedis = ctx["redis"]
        await redis.enqueue_job(
            "match_all", _job_id="match_all:after-harvest", _queue_name=default_queue_name
        )
    else:
        await _match_everyone(ctx)  # already inside a heavy job


async def _beat(redis: ArqRedis, every: float = OFFLOAD_BEAT_SECONDS) -> None:
    """Keep the offload worker's heartbeat fresh. A failed write (Redis is reached over the
    tailnet, and a busy main server can stall it) must not end the loop: without the heartbeat
    the main server quietly runs every heavy job itself."""
    while True:
        try:
            await redis.set(
                OFFLOAD_HEARTBEAT_KEY, datetime.now(UTC).isoformat(), ex=OFFLOAD_BEAT_TTL
            )
        except Exception:
            log.warning("Offload heartbeat write failed; retrying", exc_info=True)
        await asyncio.sleep(every)


INTERRUPTED = "Interrupted by worker restart"


async def cleanup_interrupted_harvests(stale_after: timedelta = timedelta(minutes=30)) -> int:
    """Mark orphaned 'running' harvest_runs (from worker restarts during deploys) as failed.

    Their source is made due again, once: if its run before was cut off too, the source most
    likely outgrows the job timeout (a big source on the small main server, with the offload
    worker down). Running it again at once would time out again every hour and starve the site,
    so it waits its usual interval instead."""
    now = datetime.now(UTC)
    async with SessionLocal() as session:
        cut = (
            await session.execute(
                update(HarvestRun)
                .where(HarvestRun.status == "running", HarvestRun.started_at < now - stale_after)
                .values(status="failed", finished_at=now, error=INTERRUPTED)
                .returning(HarvestRun.source, HarvestRun.started_at)
            )
        ).all()
        retry = set()
        for source, started in cut:
            before = await session.scalar(
                select(HarvestRun.error)
                .where(HarvestRun.source == source, HarvestRun.started_at < started)
                .order_by(HarvestRun.started_at.desc())
                .limit(1)
            )
            if before != INTERRUPTED:
                retry.add(source)
        if retry:
            # The run set last_run_at when it started, so the source would wait a whole interval.
            # Make it due again by going back to its last successful run.
            await session.execute(
                update(SourceState)
                .where(SourceState.name.in_(retry))
                .values(last_run_at=SourceState.last_success_at)
            )
        await session.commit()
        return len(cut)


async def main_startup(ctx: dict[str, Any]) -> None:
    await cleanup_interrupted_harvests()


async def offload_startup(ctx: dict[str, Any]) -> None:
    await cleanup_interrupted_harvests()
    ctx["beat"] = asyncio.create_task(_beat(ctx["redis"]))


async def offload_shutdown(ctx: dict[str, Any]) -> None:
    ctx["beat"].cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await ctx["beat"]
    await ctx["redis"].delete(OFFLOAD_HEARTBEAT_KEY)  # hand the heavy jobs back at once


async def _harvest(name: str) -> HarvestRun:
    async with SessionLocal() as session:
        run = await run_source(session, name)
    log.info("%s: %s found=%s new=%s dup=%s", name, run.status, run.found, run.new, run.duplicates)
    return run


def _summary(run: HarvestRun) -> str:
    return f"{run.source}: {run.status} found={run.found} new={run.new} dup={run.duplicates}"


@offloadable
@heavy
async def harvest_source(ctx: dict[str, Any], name: str) -> str:
    """One source on request (admin "check now"). New jobs are matched and alerted at once."""
    run = await _harvest(name)
    if run.new:
        await _after_new_jobs(ctx)
    return _summary(run)


@offloadable
@heavy
async def harvest_due(ctx: dict[str, Any]) -> list[str]:
    """Hourly: run every source whose interval has passed and that isn't paused. When anything
    new turns up, score it for everyone and send alerts straight away instead of waiting for
    the next scheduled match."""
    now = datetime.now(UTC)
    settings = get_settings()
    solo = settings.worker_role == "main" and settings.solo_harvest_every_hours
    at_least = timedelta(hours=settings.solo_harvest_every_hours) if solo else None
    runs = []
    for name, source in SOURCES.items():
        async with SessionLocal() as session:
            state = await session.get(SourceState, name)
        if is_due(source, state, now, at_least):
            runs.append(await _harvest(name))
    if any(r.new for r in runs):
        await _after_new_jobs(ctx)
    return [_summary(r) for r in runs]


async def sweep_jobs(ctx: dict[str, Any]) -> dict[str, int]:
    """Every 15 minutes: expire jobs past their deadline and close ones no harvest still sees.

    Also clear harvest runs left "running" by a worker that was stopped: a run older than the job
    timeout can't still be going. Startup only cleans up older runs, so one interrupted soon after
    it began used to stay "running", and its source wasn't due again, until the next restart.
    """
    async with SessionLocal() as session:
        result = await sweep_stale_jobs(session)
    stale_after = timedelta(seconds=WorkerSettings.job_timeout + 60)
    result["interrupted"] = await cleanup_interrupted_harvests(stale_after)
    return result


async def match_user(ctx: dict[str, Any], user_id: str) -> str:
    async with SessionLocal() as session:
        user = await session.get(User, uuid.UUID(user_id))
        if user is None or not user.is_active:
            return "skipped"
        llm = get_matching_llm(await session.get(UserSettings, user.id))
        run = await run_matching(session, user, llm)
        auto = await auto_apply(session, user)
        alerted = await send_alerts(session, user)
    redis: ArqRedis | None = ctx.get("redis")
    if redis is not None:
        # In its own job: each letter is an LLM call, and match_all holds the heavy slot.
        await redis.enqueue_job("predraft_letters", user_id, _job_id=f"predraft_letters:{user_id}")
    return (
        f"{user_id}: passed={run.passed}/{run.considered} llm={run.llm_scored} auto={auto} "
        f"alerted={alerted} {run.error[:100]}"
    )


async def dispatch(ctx: dict[str, Any]) -> dict[str, int]:
    """Every minute: send applications that are due, and record that the worker is alive."""
    await ctx["redis"].set(HEARTBEAT_KEY, datetime.now(UTC).isoformat(), ex=600)
    async with SessionLocal() as session:
        results = await dispatch_due(session)
    async with SessionLocal() as session:
        for outcome, n in (await dispatch_outreach(session)).items():
            results[f"outreach_{outcome}"] = n
    async with SessionLocal() as session:
        for outcome, n in (await followup.dispatch_due(session, datetime.now(UTC))).items():
            results[f"followup_{outcome}"] = n
    return results


async def outreach_followups(ctx: dict[str, Any]) -> int:
    """Hourly: prepare follow-ups for outreach emails that got no reply."""
    async with SessionLocal() as session:
        return await followup.prepare_due(session, datetime.now(UTC))


@offloadable
async def mail_sync(ctx: dict[str, Any]) -> int:
    """Every 10 minutes: notice replies to emails sent for students with reply tracking on."""
    async with SessionLocal() as session:
        return await replies.sync_all(session, datetime.now(UTC))


async def check_suggestion(ctx: dict[str, Any], suggestion_id: str) -> str:
    """Look for the public job board of a company a student suggested."""
    async with SessionLocal() as session:
        await discovery.check_suggestion(session, uuid.UUID(suggestion_id))
    return "checked"


@offloadable
@heavy
async def mine_boards(ctx: dict[str, Any]) -> int:
    """Daily: queue company boards that stored listings link to but nobody tracks yet."""
    async with SessionLocal() as session:
        return await discovery.mine_boards(session)


async def sync_coding_profile(ctx: dict[str, Any], profile_id: str) -> str:
    """Read one coding profile now (a student linked it or pressed Sync)."""
    async with SessionLocal() as session:
        profile = await session.get(CodingProfile, uuid.UUID(profile_id))
        if profile is None:
            return "gone"
        async with HttpFetcher(min_interval=codeforces.MIN_INTERVAL) as fetcher:
            await coding_sync.sync_profile(session, profile, fetcher, datetime.now(UTC))
        return profile.sync_error or "ok"


@offloadable
async def coding_due(ctx: dict[str, Any]) -> int:
    """Hourly: coding profiles not read in the last 20 hours."""
    async with SessionLocal() as session:
        return await coding_sync.sync_due(session, datetime.now(UTC))


async def daily_picks(ctx: dict[str, Any]) -> int:
    """Hourly: Telegram picks for students whose chosen hour has come."""
    async with SessionLocal() as session:
        return await copilot.picks_due(session, datetime.now(UTC))


async def telegram_poll(ctx: dict[str, Any]) -> int:
    """Every minute, if a bot is configured: connect accounts that pressed Start."""
    if not telegram.enabled():
        return 0
    offset = int(await ctx["redis"].get(TELEGRAM_OFFSET_KEY) or 0)
    async with SessionLocal() as session:
        new_offset = await telegram.poll_updates(session, offset)
    if new_offset != offset:
        await ctx["redis"].set(TELEGRAM_OFFSET_KEY, new_offset)
    return new_offset


async def program_reminders(ctx: dict[str, Any]) -> int:
    """Hourly: remind students about programs whose applications are about to open."""
    async with SessionLocal() as session:
        return await send_program_reminders(session)


@offloadable
@heavy
async def signals_due(ctx: dict[str, Any]) -> int:
    """Every two hours: read funding news and the HN hiring thread for hiring signals."""
    if not get_settings().signals:
        return 0
    now = datetime.now(UTC)
    async with SessionLocal() as session, HttpFetcher() as fetcher:
        run = await collect_signals(session, fetcher, now)
    async with SessionLocal() as session:
        await collect_contacts(session, now)  # addresses published in jobs and hiring posts
    return run.new


async def cleanup(ctx: dict[str, Any]) -> dict[str, int]:
    """Daily: remove old closed jobs, logs and expired codes."""
    async with SessionLocal() as session:
        return await purge(session)


async def predraft_letters(ctx: dict[str, Any], user_id: str) -> int:
    """Cover letters for a student's best matches on sites they apply on themselves."""
    async with SessionLocal() as session:
        user = await session.get(User, uuid.UUID(user_id))
        if user is None or not user.is_active:
            return 0
        return await predraft(session, user, datetime.now(UTC))


async def prepare_application(ctx: dict[str, Any], application_id: str) -> str:
    """Write the cover letter and tailored resume after a student taps Apply."""
    from app.services.applying.service import finish_draft

    async with SessionLocal() as session:
        status = await finish_draft(session, uuid.UUID(application_id))
    return f"{application_id}: {status}"


async def read_scanned_resume(ctx: dict[str, Any], resume_id: str) -> str:
    """Read a scanned resume's pages with Gemini, then read the resume. On the main worker:
    the uploaded file is on this machine."""
    from app.services.resume.scanned import read_scanned

    async with SessionLocal() as session:
        return f"{resume_id}: {await read_scanned(session, uuid.UUID(resume_id))}"


@heavy
async def analyze_application(ctx: dict[str, Any], application_id: str) -> str:
    """Read an application form and prepare the answers."""
    from app.services.applying.forms import analyze

    async with SessionLocal() as session:
        app = await analyze(session, uuid.UUID(application_id))
    return f"{application_id}: {app.status} ({app.channel})"


async def digests(ctx: dict[str, Any]) -> int:
    """Hourly: daily digests for students whose local time has passed 8 am, and the one
    reminder for those who never uploaded a resume."""
    from app.services.setup_reminder import send_setup_reminders

    async with SessionLocal() as session:
        sent = await send_due_digests(session)
        return sent + await send_setup_reminders(session)


@heavy
async def match_all(ctx: dict[str, Any]) -> int:
    """Hourly, after harvesting: rescore everyone who has set preferences."""
    return await _match_everyone(ctx)


async def _match_everyone(ctx: dict[str, Any]) -> int:
    async with SessionLocal() as session:
        ids = list(
            await session.scalars(
                select(User.id)
                .join(Preferences, Preferences.user_id == User.id)
                .where(User.is_active)
                .order_by(User.last_seen_at.desc().nulls_last())
            )
        )
    for user_id in ids:
        await match_user(ctx, str(user_id))
    return len(ids)


class WorkerSettings:
    functions = [
        harvest_source, harvest_due, match_user, match_all, dispatch, digests,
        analyze_application, prepare_application, predraft_letters, cleanup, telegram_poll,
        program_reminders,
        signals_due, outreach_followups, mail_sync, daily_picks, check_suggestion, mine_boards,
        sync_coding_profile, coding_due, sweep_jobs, read_scanned_resume,
    ]  # fmt: skip
    cron_jobs = [
        cron(harvest_due, minute=7, run_at_startup=True),
        cron(match_all, minute=37),
        cron(dispatch, second=0),  # every minute
        cron(telegram_poll, second=30),  # every minute
        cron(digests, minute=15),
        cron(program_reminders, minute=25),
        cron(signals_due, hour=set(range(0, 24, 2)), minute=50),
        cron(outreach_followups, minute=45),
        cron(mail_sync, minute=set(range(3, 60, 10))),
        cron(daily_picks, minute=5),
        cron(cleanup, hour=3, minute=40),
        cron(mine_boards, hour=4, minute=17),
        cron(coding_due, minute=27),
        cron(sweep_jobs, minute={2, 17, 32, 47}, run_at_startup=True),
    ]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    on_startup = main_startup
    job_timeout = 1800
    # Job ids stop duplicates while one is queued; a kept result would also block re-running it.
    keep_result = 0
    max_jobs = get_settings().worker_max_jobs
    max_tries = 60  # a heavy job may come back many times while another runs (30 min at most)


class OffloadWorkerSettings:
    """The worker on a second machine: `arq app.workers.main.OffloadWorkerSettings` with
    WORKER_ROLE=offload. Only jobs that need no uploaded files; schedules stay on the main
    worker."""

    functions = [
        harvest_source, harvest_due, mine_boards, signals_due, mail_sync, coding_due,
    ]  # fmt: skip
    queue_name = OFFLOAD_QUEUE
    on_startup = offload_startup
    on_shutdown = offload_shutdown
    redis_settings = WorkerSettings.redis_settings
    job_timeout = WorkerSettings.job_timeout
    keep_result = 0
    max_jobs = get_settings().worker_max_jobs
    max_tries = WorkerSettings.max_tries
