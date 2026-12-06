"""Personal application & outreach outcomes (reply rates, trends, median response time)."""

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter

from app.deps import SessionDep, VerifiedUser
from app.services import outcomes as service

router = APIRouter(prefix="/outcomes", tags=["outcomes"])


@router.get("")
async def read_outcomes(user: VerifiedUser, session: SessionDep) -> dict[str, Any]:
    return (await service.compute(session, user.id, datetime.now(UTC))).to_dict()
