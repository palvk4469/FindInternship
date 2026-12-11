"""Companies a student follows and searches they've saved, for instant alerts."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import func, select

from app.api.jobs import filtered_jobs
from app.deps import SessionDep, VerifiedUser
from app.models import Job, Watch
from app.schemas.jobs import SignalBrief
from app.schemas.watches import WatchIn, WatchOut
from app.services import openings
from app.services.signals import latest_by_company
from app.services.watches import describe
from app.sources.normalize import normalize_company

router = APIRouter(prefix="/watches", tags=["watches"])

MAX_WATCHES = 30
RECENT = timedelta(days=30)


async def watch_out(session: SessionDep, watch: Watch, now: datetime) -> WatchOut:
    f = watch.filters or {}
    stmt = filtered_jobs(
        watch.query, job_type=f.get("job_type", ""), workplace=f.get("workplace", ""),
        paid_only=bool(f.get("paid_only")), min_stipend=f.get("min_stipend"),
        company_norm=watch.company_norm, location=f.get("location", ""),
        max_years=f.get("max_years"),
    ).subquery()  # fmt: skip
    open_jobs, new_jobs = (
        await session.execute(
            select(func.count(), func.count().filter(stmt.c.first_seen > now - RECENT))
        .select_from(stmt)
        )
    ).one()  # fmt: skip
    months = (
        (await openings.history(session, [watch.company_norm])).get(watch.company_norm, [])
        if watch.company_norm
        else []
    )
    sig = (
        (await latest_by_company(session, [watch.company_norm], now)).get(watch.company_norm)
        if watch.company_norm
        else None
    )
    return WatchOut(
        id=watch.id, label=describe(watch), company=watch.company, query=watch.query,
        filters=f, created_at=watch.created_at, open_jobs=open_jobs, new_jobs=new_jobs,
        history=[f"{m:%Y-%m}" for m in months[-12:]], usually_opens=openings.usually_opens(months),
        signal=SignalBrief.model_validate(sig) if sig else None,
    )  # fmt: skip


@router.get("")
async def list_watches(user: VerifiedUser, session: SessionDep) -> list[WatchOut]:
    rows = await session.scalars(
        select(Watch).where(Watch.user_id == user.id).order_by(Watch.created_at.desc())
    )
    now = datetime.now(UTC)
    return [await watch_out(session, w, now) for w in rows]


@router.post("", status_code=201)
async def create_watch(body: WatchIn, user: VerifiedUser, session: SessionDep) -> WatchOut:
    company = body.company.strip()
    company_norm = normalize_company(company) if company else ""
    if company and not company_norm:
        raise HTTPException(422, "That company name has no letters or numbers in it.")
    query = " ".join(body.query.split())
    filters = body.filters.model_dump(exclude_defaults=True)
    if not (company_norm or query or filters):
        raise HTTPException(422, "Follow a company or save a search with at least one filter.")
    existing = list(await session.scalars(select(Watch).where(Watch.user_id == user.id)))
    for w in existing:
        if (w.company_norm, w.query.lower(), w.filters or {}) == (
            company_norm,
            query.lower(),
            filters,
        ):
            return await watch_out(session, w, datetime.now(UTC))  # already there
    if len(existing) >= MAX_WATCHES:
        raise HTTPException(409, f"You can follow up to {MAX_WATCHES}. Remove one first.")
    if company_norm:
        # Show the company name as listings spell it, if FindIntern has seen it.
        seen = await session.scalar(
            select(Job.company).where(Job.company_norm == company_norm)
            .group_by(Job.company).order_by(func.count().desc()).limit(1)
        )  # fmt: skip
        company = seen or company
    watch = Watch(user_id=user.id, company=company[:300], company_norm=company_norm[:300],
                  query=query, filters=filters)  # fmt: skip
    session.add(watch)
    await session.commit()
    await session.refresh(watch)
    return await watch_out(session, watch, datetime.now(UTC))


@router.delete("/{watch_id}", status_code=204)
async def delete_watch(watch_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> Response:
    watch = await session.get(Watch, watch_id)
    if watch is None or watch.user_id != user.id:
        raise HTTPException(404, "Not found")
    await session.delete(watch)
    await session.commit()
    return Response(status_code=204)
