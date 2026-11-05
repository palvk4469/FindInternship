"""A public list of programs that pay students, from official sites. No login."""

from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel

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
                **p.model_dump(exclude={"url", "open_months", "last_verified"}),
                url=str(p.url),
                last_verified=p.last_verified.isoformat(),
                opening_soon=p.id in soon,
            )
            for p in service.current(today)
        ],
    )
