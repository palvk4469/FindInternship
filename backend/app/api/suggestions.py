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
from app.sources.normalize import normalize_company, safe_url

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
    votes: int  # students who suggested this company
    tracked: bool  # a board with this company name already exists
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
        session.add(BoardSuggestion(user_id=user.id, company=company, company_norm=company_norm,
                                    url=url))  # fmt: skip
        await session.commit()
    return Message(message=f"Thanks! The person who runs this FindIntern will look at {company}.")


@router.get("")
async def list_suggestions(user: AdminUser, session: SessionDep) -> list[SuggestionOut]:
    """One row per company (the first suggestion), most-requested first."""
    rows = list(await session.scalars(select(BoardSuggestion).order_by(BoardSuggestion.created_at)))
    tracked = {normalize_company(c) for c in await session.scalars(select(CompanyBoard.company))}
    votes = dict(
        (
            await session.execute(
                select(BoardSuggestion.company_norm, func.count()).group_by(
                    BoardSuggestion.company_norm
                )
            )
        ).all()
    )
    first: dict[str, BoardSuggestion] = {}
    urls: dict[str, str] = {}
    for row in rows:
        first.setdefault(row.company_norm, row)
        if row.url:
            urls.setdefault(row.company_norm, row.url)  # show any link a student gave
    out = [
        SuggestionOut(id=s.id, company=s.company, url=urls.get(norm, ""), status=s.status,
                      votes=votes.get(norm, 1), tracked=norm in tracked, created_at=s.created_at)
        for norm, s in first.items()
    ]  # fmt: skip
    return sorted(out, key=lambda s: (s.status != "new", -s.votes, s.created_at))


@router.patch("/{suggestion_id}")
async def update_suggestion(
    suggestion_id: uuid.UUID, body: SuggestionUpdate, user: AdminUser, session: SessionDep
) -> Message:
    row = await session.get(BoardSuggestion, suggestion_id)
    if row is None:
        raise HTTPException(404, "Not found")
    same = await session.scalars(
        select(BoardSuggestion).where(BoardSuggestion.company_norm == row.company_norm)
    )
    for s in same:
        s.status = body.status
    await session.commit()
    return Message(message="Saved.")
