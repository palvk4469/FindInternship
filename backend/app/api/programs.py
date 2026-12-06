"""A public list of programs that pay students, from official sites. No login."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import select

from app.deps import SessionDep, VerifiedUser
from app.models import ProgramReminder
from app.services import programs as service

router = APIRouter(tags=["programs"])


class ProgramOut(BaseModel):
    id: str
    name: str
    url: str
    kind: str
    what: str
    eligibility: str
    stipend: str
    length: str
    applications: str
    last_verified: str
    opening_soon: bool
    open_months: list[int]  # months (1-12) applications usually open; empty if not stated


class ProgramList(BaseModel):
    note: str
    programs: list[ProgramOut]


@router.get("/programs")
async def list_programs() -> ProgramList:
    today = datetime.now(UTC).date()
    soon = {p.id for p in service.opening_soon(today)}
    return ProgramList(
        note=service.load().note,
        programs=[
            ProgramOut(
                **p.model_dump(exclude={"url", "last_verified"}),
                url=str(p.url),
                last_verified=p.last_verified.isoformat(),
                opening_soon=p.id in soon,
            )
            for p in service.current(today)
        ],
    )


@router.get("/programs/reminders")
async def my_reminders(user: VerifiedUser, session: SessionDep) -> list[str]:
    """Programs this student asked to be reminded about."""
    rows = await session.scalars(
        select(ProgramReminder.program_id).where(ProgramReminder.user_id == user.id)
    )
    return list(rows)


@router.put("/programs/{program_id}/reminder", status_code=204)
async def remind_me(program_id: str, user: VerifiedUser, session: SessionDep) -> Response:
    """Email (and Telegram, if connected) about a week before applications usually open."""
    today = datetime.now(UTC).date()
    program = next((p for p in service.current(today) if p.id == program_id), None)
    if program is None:
        raise HTTPException(404, "No such program")
    if not program.open_months:
        raise HTTPException(422, "Its official site doesn't say when applications open.")
    if await session.get(ProgramReminder, (user.id, program_id)) is None:
        session.add(ProgramReminder(user_id=user.id, program_id=program_id))
        await session.commit()
    return Response(status_code=204)


@router.delete("/programs/{program_id}/reminder", status_code=204)
async def stop_reminding(program_id: str, user: VerifiedUser, session: SessionDep) -> Response:
    row = await session.get(ProgramReminder, (user.id, program_id))
    if row is not None:
        await session.delete(row)
        await session.commit()
    return Response(status_code=204)
