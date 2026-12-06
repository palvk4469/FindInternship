"""Students suggest companies to track; admins review them next to the company boards."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app.deps import AdminUser, SessionDep, VerifiedUser
from app.models import BoardSuggestion, CompanyBoard
from app.ratelimit import limit
from app.schemas.auth import Message
from app.services import discovery
from app.sources.normalize import normalize_company, safe_url
from app.workers.queue import enqueue

router = APIRouter(prefix="/suggestions", tags=["sources"])


class SuggestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: str = Field(min_length=1, max_length=200)
    url: str = Field(default="", max_length=500)


class SuggestionOut(BaseModel):
    id: uuid.UUID
    company: str
    url: str
    status: str
    votes: int  # students who suggested this company (0 for boards FindIntern found itself)
    tracked: bool  # a board with this company name already exists
    origin: str = "student"
    # The public board found for it, if any, and what it listed when checked.
    provider: str = ""
    token: str = ""
    job_count: int = 0
    india_count: int = 0
    student_count: int = 0
    checked_at: datetime | None = None
    check_error: str = ""
    created_at: datetime


class SuggestionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["added", "dismissed"]


@router.post("", dependencies=[Depends(limit("suggest", per_user=(10, 86_400)))])
async def suggest(body: SuggestionIn, user: VerifiedUser, session: SessionDep) -> Message:
    company = " ".join(body.company.split())
    company_norm = normalize_company(company)
    if not company_norm:
        raise HTTPException(422, "That company name has no letters or numbers in it.")
    url = body.url.strip()
    if url and not safe_url(url):
        raise HTTPException(422, "The careers page must be an http(s) link.")
    existing = await session.scalar(
        select(BoardSuggestion).where(
            BoardSuggestion.user_id == user.id, BoardSuggestion.company_norm == company_norm
        )
    )
    if existing is None:
        row = BoardSuggestion(user_id=user.id, company=company, company_norm=company_norm, url=url)
        session.add(row)
        await session.commit()
        await enqueue("check_suggestion", str(row.id))
    return Message(message=f"Thanks! The person who runs this FindIntern will look at {company}.")


@router.get("")
async def list_suggestions(user: AdminUser, session: SessionDep) -> list[SuggestionOut]:
    """One row per company (the first suggestion), most-requested first."""
    rows = list(await session.scalars(select(BoardSuggestion).order_by(BoardSuggestion.created_at)))
    tracked = {normalize_company(c) for c in await session.scalars(select(CompanyBoard.company))}
    tracked_boards = set((await session.execute(select(CompanyBoard.provider,
                                                       CompanyBoard.token))).all())  # fmt: skip
    votes = dict(
        (
            await session.execute(
                select(BoardSuggestion.company_norm, func.count())
                .where(BoardSuggestion.origin == "student")
                .group_by(BoardSuggestion.company_norm)
            )
        ).all()
    )
    first: dict[str, BoardSuggestion] = {}
    urls: dict[str, str] = {}
    boards: dict[str, BoardSuggestion] = {}
    for row in rows:
        first.setdefault(row.company_norm, row)
        if row.url:
            urls.setdefault(row.company_norm, row.url)  # show any link a student gave
        if row.provider and row.company_norm not in boards:
            boards[row.company_norm] = row
    out = []
    for norm, s in first.items():
        b = boards.get(norm)
        out.append(SuggestionOut(
            id=s.id, company=s.company, url=urls.get(norm, ""), status=s.status,
            votes=votes.get(norm, 0),
            tracked=norm in tracked or (b is not None and (b.provider, b.token) in tracked_boards),
            origin=s.origin, created_at=s.created_at,
            checked_at=(b or s).checked_at, check_error="" if b else s.check_error,
            **({"provider": b.provider, "token": b.token, "job_count": b.job_count,
                "india_count": b.india_count, "student_count": b.student_count} if b else {}),
        ))  # fmt: skip
    return sorted(out, key=lambda s: (s.status != "new", -s.votes, -s.student_count, s.created_at))


@router.patch("/{suggestion_id}")
async def update_suggestion(
    suggestion_id: uuid.UUID, body: SuggestionUpdate, user: AdminUser, session: SessionDep
) -> Message:
    """Added: start tracking the board that was found, if any. Applies to the whole company."""
    row = await session.get(BoardSuggestion, suggestion_id)
    if row is None:
        raise HTTPException(404, "Not found")
    same = list(
        await session.scalars(
            select(BoardSuggestion).where(BoardSuggestion.company_norm == row.company_norm)
        )
    )
    for s in same:
        s.status = body.status
    found = next((s for s in same if s.provider and s.token), None)
    message = "Saved."
    if body.status == "added" and found is not None:
        await discovery.track(session, found.provider, found.token, found.company,
                              found.job_count)  # fmt: skip
        message = f"Tracking {found.company} ({found.provider}: {found.token})."
    await session.commit()
    if body.status == "added" and found is not None:
        await enqueue("harvest_source", found.provider)
    return Message(message=message)


@router.post("/{suggestion_id}/check", status_code=202)
async def recheck(suggestion_id: uuid.UUID, user: AdminUser, session: SessionDep) -> Message:
    row = await session.get(BoardSuggestion, suggestion_id)
    if row is None:
        raise HTTPException(404, "Not found")
    await enqueue("check_suggestion", str(row.id))
    return Message(message="Checking for a public job board…")
