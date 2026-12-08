"""Run a source: fetch listings, store them, link duplicates and close stale ones."""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CompanyBoard, HarvestRun, Job, SourceState
from app.services import openings
from app.services.dedupe import link_duplicates, promote_orphans
from app.sources import SOURCES, Board, HarvestContext, RawJob, Source
from app.sources.fetch import BlockedError, HttpFetcher, SourceError
from app.sources.normalize import (
    INTERN_TITLE,
    apply_kind_for,
    canonical_key,
    city_of,
    detect_workplace,
    infer_job_type,
    level_of,
    min_years_of,
    normalize_company,
    normalize_role,
    normalize_url,
    parse_stipend,
    safe_url,
    stipend_from_text,
)
from app.sources.scam import flags_for

log = logging.getLogger(__name__)

STALE_AFTER = timedelta(days=21)  # for sources that don't list every job each run
MISSED_RUNS_TO_CLOSE = 2
BLOCKED_PAUSE = timedelta(hours=24)
# The hourly check starts a few seconds later each time a source runs after another; without
# some slack an hourly source would only be due every other hour.
DUE_SLACK = timedelta(minutes=10)


def _cut(value: str, n: int) -> str:
    return value[:n] if value else ""


def job_fields(source: Source, raw: RawJob) -> dict[str, Any]:
    job_type = raw.job_type or infer_job_type(raw.role, raw.job_type_hint)
    if job_type != "internship" and INTERN_TITLE.search(raw.role):
        job_type = "internship"  # the title wins over a board's "full time" tag
    workplace = raw.workplace or detect_workplace(raw.location, raw.role)
    stipend_min, stipend_max = raw.stipend_min, raw.stipend_max
    if stipend_min is None and raw.stipend_text:
        stipend_min, stipend_max = parse_stipend(raw.stipend_text)
    if stipend_min is None and raw.description:
        stipend_min, stipend_max = stipend_from_text(raw.description)
    company_norm = normalize_company(raw.company)
    role_norm = normalize_role(raw.role)
    city = city_of(raw.location, workplace)
    apply_url = safe_url(raw.apply_url, allow_mailto=True) or raw.url
    return {
        "board": raw.board,
        "url": _cut(raw.url, 1000),
        "apply_url": _cut(apply_url, 1000),
        "apply_key": _cut(normalize_url(apply_url), 1000),
        "apply_kind": apply_kind_for(apply_url),
        "company": _cut(raw.company.strip(), 300),
        "company_norm": _cut(company_norm, 300),
        "role": _cut(raw.role.strip(), 300),
        "role_norm": _cut(role_norm, 300),
        "location": _cut(raw.location, 500),
        "city": _cut(city, 100),
        "workplace": workplace,
        "job_type": job_type,
        "level": level_of(raw.role, raw.description, job_type),
        "min_years": min_years_of(raw.role, raw.description, job_type),
        "stipend_text": _cut(raw.stipend_text, 200),
        "stipend_min": stipend_min,
        "stipend_max": stipend_max,
        "duration_months": raw.duration_months,
        "skills": raw.skills[:30],
        "description": raw.description[:20_000],
        "posted_at": raw.posted_at,
        "deadline": raw.deadline,
        "flags": flags_for(
            description=raw.description,
            apply_url=apply_url,
            stipend_min=stipend_min,
            job_type=job_type,
        ),  # fmt: skip
        "canonical_key": _cut(canonical_key(company_norm, role_norm, city), 700),
        "raw": raw.raw,
    }


@dataclass
class _Stats:
    found: int = 0
    new: int = 0
    updated: int = 0
    fresh: list[Job] = field(default_factory=list)  # new, changed or relisted


def _prepare(source: Source, raws: list[RawJob]) -> dict[str, dict[str, Any]]:
    """Each listing's stored fields, for the first copy of each id (as `_store` uses)."""
    out: dict[str, dict[str, Any]] = {}
    for r in raws:
        if r.external_id not in out and not r.touch_only and safe_url(r.url):
            out[r.external_id] = job_fields(source, r)
    return out


async def _store(
    session: AsyncSession,
    source: Source,
    raws: list[RawJob],
    now: datetime,
    prepared: dict[str, dict[str, Any]],
) -> tuple[_Stats, list[Job], set[str]]:
    """`prepared` comes from `_prepare`, run before any transaction is open."""
    stats = _Stats(found=len(raws))
    ids = [r.external_id for r in raws]
    existing = {
        j.external_id: j
        for j in await session.scalars(
            select(Job).where(Job.source == source.name, Job.external_id.in_(ids))
        )
    }
    touched: list[Job] = []
    seen: set[str] = set()
    for raw in raws:
        if raw.external_id in seen or not safe_url(raw.url):
            continue
        seen.add(raw.external_id)
        job = existing.get(raw.external_id)
        if raw.touch_only:
            if job is not None:
                job.last_seen, job.missed_runs = now, 0
            continue
        fields = prepared[raw.external_id]
        if job is None:
            job = Job(source=source.name, external_id=raw.external_id, first_seen=now,
                      last_seen=now, status="open", **fields)  # fmt: skip
            session.add(job)
            stats.new += 1
            stats.fresh.append(job)
        else:
            changed = any(getattr(job, k) != v for k, v in fields.items())
            for k, v in fields.items():
                setattr(job, k, v)
            relisted = job.status == "closed"
            if relisted:
                job.status = "open"
            job.last_seen, job.missed_runs = now, 0
            if changed:
                stats.updated += 1
            if changed or relisted:
                stats.fresh.append(job)
        touched.append(job)
    await session.flush()
    return stats, touched, seen


async def _close_stale(
    session: AsyncSession, source: Source, ctx: HarvestContext, seen: set[str], now: datetime
) -> int:
    closed: list[Job] = []
    open_jobs = await session.scalars(
        select(Job).where(Job.source == source.name, Job.status == "open")
    )
    for job in open_jobs:
        if job.deadline and job.deadline < now:
            job.status = "expired"
        elif job.external_id in seen:
            continue
        elif source.complete_listing and (
            not source.uses_boards or job.board in ctx.completed_boards
        ):
            job.missed_runs += 1
            if job.missed_runs >= MISSED_RUNS_TO_CLOSE:
                job.status = "closed"
        elif not source.complete_listing and job.last_seen < now - STALE_AFTER:
            job.status = "closed"
        if job.status != "open":
            closed.append(job)
    await promote_orphans(session, [j.id for j in closed if j.duplicate_of is None])
    return len(closed)


async def _state(session: AsyncSession, name: str) -> SourceState:
    state = await session.get(SourceState, name)
    if state is None:
        state = SourceState(name=name, enabled=SOURCES[name].enabled_by_default)
        session.add(state)
    return state


async def run_source(
    session: AsyncSession,
    name: str,
    *,
    fetcher: HttpFetcher | None = None,
    now: datetime | None = None,
) -> HarvestRun:
    source = SOURCES[name]
    now = now or datetime.now(UTC)
    state = await _state(session, name)
    run = HarvestRun(source=name, started_at=now)
    session.add(run)
    state.last_run_at = now

    boards = []
    if source.uses_boards:
        rows = await session.scalars(
            select(CompanyBoard).where(CompanyBoard.provider == name, CompanyBoard.enabled)
        )
        boards = list(rows)
    known = set(
        await session.scalars(
            select(Job.external_id).where(Job.source == name, Job.status == "open")
        )
    )
    # End the transaction before fetching: a large harvest spends minutes on the network, and an
    # open transaction would hold its locks all that time (blocking migrations and vacuum).
    await session.commit()
    own_fetcher = fetcher is None
    fetcher = fetcher or HttpFetcher(min_interval=source.min_interval)
    ctx = HarvestContext(
        fetcher=fetcher, boards=[Board(b.token, b.company) for b in boards], known_ids=known
    )
    raws: list[RawJob] = []
    try:
        async for raw in source.discover(ctx):
            raws.append(raw)
    except BlockedError as exc:
        run.status, run.error = "blocked", str(exc)
    except SourceError as exc:
        run.status, run.error = "failed", str(exc)
    finally:
        if own_fetcher:
            await fetcher.__aexit__(None, None, None)

    # Normalising thousands of descriptions takes minutes of CPU on a big run: do it before the
    # session is touched again, off the event loop, so no transaction is open meanwhile.
    prepared = await asyncio.to_thread(_prepare, source, raws)

    if source.uses_boards:
        for b in boards:
            if b.token in ctx.board_errors:
                b.last_error = ctx.board_errors[b.token]
            elif b.token in ctx.board_counts:  # read, even if only partly (very large boards)
                b.last_error, b.job_count = "", ctx.board_counts[b.token]

    stats, touched, seen = await _store(session, source, raws, now, prepared)
    run.found, run.new, run.updated = stats.found, stats.new, stats.updated
    # Unchanged listings were checked for duplicates when they arrived, and every newer listing
    # is checked against them, so only new, changed and relisted ones need it: one query each,
    # which over a slow link (the offload worker) used to take minutes for a big board source.
    run.duplicates = await link_duplicates(session, stats.fresh)
    await openings.record(session, touched, now)
    if run.status == "running":
        run.closed = await _close_stale(session, source, ctx, seen, now)
        run.status = "partial" if ctx.board_errors else "ok"
        if ctx.board_errors:
            run.error = "; ".join(f"{k}: {v}" for k, v in ctx.board_errors.items())[:2000]

    if run.status in ("ok", "partial"):
        state.last_success_at, state.consecutive_failures, state.last_error = now, 0, ""
        state.paused_until = None
    else:
        state.consecutive_failures += 1
        state.last_error = run.error[:500]
        pause = (
            BLOCKED_PAUSE
            if run.status == "blocked"
            else timedelta(hours=min(2**state.consecutive_failures, 24))
        )
        state.paused_until = now + pause
        log.warning("source %s %s: %s", name, run.status, run.error)
    run.finished_at = datetime.now(UTC)
    await session.commit()
    return run


def is_due(
    source: Source, state: SourceState | None, now: datetime, at_least: timedelta | None = None
) -> bool:
    if state is None:
        return True
    if not state.enabled or (state.paused_until and state.paused_until > now):
        return False
    every = max(source.run_every, at_least) if at_least else source.run_every
    return state.last_run_at is None or state.last_run_at < now - every + DUE_SLACK


async def sweep_stale_jobs(session: AsyncSession, now: datetime | None = None) -> dict[str, int]:
    """For every source at once, and between harvests: jobs past their deadline are expired,
    and jobs no harvest has seen for STALE_AFTER are closed. A harvest updates these only for
    its own source, and only when it succeeds, so a failing or paused source (or a deadline
    that passes between runs) would otherwise keep dead jobs on every list."""
    now = now or datetime.now(UTC)
    expired = await session.execute(
        update(Job)
        .where(Job.status == "open", Job.deadline.is_not(None), Job.deadline < now)
        .values(status="expired")
    )
    closed = await session.execute(
        update(Job)
        .where(Job.status == "open", Job.last_seen < now - STALE_AFTER)
        .values(status="closed")
    )
    await session.commit()
    return {"expired": expired.rowcount or 0, "closed": closed.rowcount or 0}  # type: ignore[attr-defined]


BACKFILL_BATCH = 500


async def backfill_derived(session: AsyncSession, batch: int = BACKFILL_BATCH) -> int:
    """Work out, for open jobs stored before it existed, what `job_fields` now derives: the
    level, interns tagged full-time by their board, and yearly salaries in lakh (once divided
    by 12 twice). Runs in batches, committing each, so a small server stays responsive.
    Returns how many jobs changed."""
    changed, after = 0, None
    while True:
        stmt = select(Job).where(Job.status == "open").order_by(Job.id).limit(batch)
        if after is not None:
            stmt = stmt.where(Job.id > after)
        jobs = list(await session.scalars(stmt))
        if not jobs:
            return changed
        for job in jobs:
            before = (job.job_type, job.level, job.min_years, job.stipend_min, job.stipend_max)
            if job.job_type != "internship" and INTERN_TITLE.search(job.role):
                job.job_type = "internship"
            job.level = level_of(job.role, job.description, job.job_type)
            job.min_years = min_years_of(job.role, job.description, job.job_type)
            if re.search(r"lakh", f"{job.stipend_text} {job.description[:20_000]}", re.I):
                lo, hi = parse_stipend(job.stipend_text) if job.stipend_text else (None, None)
                if lo is None:
                    lo, hi = stipend_from_text(job.description)
                if lo is not None:
                    job.stipend_min, job.stipend_max = lo, hi
            after_fix = (job.job_type, job.level, job.min_years, job.stipend_min, job.stipend_max)
            changed += before != after_fix
        after = jobs[-1].id
        await session.commit()
        session.expunge_all()
