"""The short in-app feedback question: students answer it, admins read the answers."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.deps import AdminUser, CurrentUser, SessionDep
from app.models import Feedback, User
from app.ratelimit import limit
from app.schemas.auth import Message

router = APIRouter(prefix="/feedback", tags=["feedback"])

Topic = Literal[
    "too_few_jobs", "no_replies", "matches_off", "stale_listings", "slow_or_confusing",
    "something_else",
]  # fmt: skip


class FeedbackIn(BaseModel):
    topic: Topic
    note: str = Field(default="", max_length=1000)
    page: str = Field(default="", max_length=200)


class FeedbackOut(BaseModel):
    id: uuid.UUID
    topic: str
    note: str
    page: str
    email: str | None
    created_at: datetime


class FeedbackSummary(BaseModel):
    counts: dict[str, int]
    items: list[FeedbackOut]


@router.post("", dependencies=[Depends(limit("feedback", per_user=(10, 86400)))])
async def send_feedback(body: FeedbackIn, user: CurrentUser, session: SessionDep) -> Message:
    page = body.page if body.page.startswith("/") else ""
    session.add(Feedback(user_id=user.id, topic=body.topic, note=body.note.strip(), page=page))
    await session.commit()
    return Message(message="Thanks. This tells us what to fix first.")


@router.get("")
async def list_feedback(admin: AdminUser, session: SessionDep) -> FeedbackSummary:
    counts = dict(
        (await session.execute(select(Feedback.topic, func.count()).group_by(Feedback.topic))).all()
    )
    rows = await session.execute(
        select(Feedback, User.email)
        .outerjoin(User, User.id == Feedback.user_id)
        .order_by(Feedback.created_at.desc())
        .limit(200)
    )
    items = [
        FeedbackOut(
            id=f.id, topic=f.topic, note=f.note, page=f.page, email=email, created_at=f.created_at
        )  # fmt: skip
        for f, email in rows.all()
    ]
    return FeedbackSummary(counts=counts, items=items)
