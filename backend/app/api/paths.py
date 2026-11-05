"""Public career paths: what to learn next, and how much each skill shows up in real
internship listings. No login."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.deps import SessionDep
from app.services import paths as service

router = APIRouter(tags=["paths"])


class PathSummary(BaseModel):
    id: str
    title: str
    for_who: str
    summary: str
    steps: int


class StepOut(BaseModel):
    id: str
    title: str
    why: str
    skills: list[str]
    demand: dict[str, int | None]  # skill -> percent of open internships that mention it
    resources: list[dict[str, str]]
    project: str


class PathOut(BaseModel):
    id: str
    title: str
    for_who: str
    summary: str
    listings_counted: int
    steps: list[StepOut]


@router.get("/paths")
async def list_paths() -> list[PathSummary]:
    return [
        PathSummary(
            id=p.id, title=p.title, for_who=p.for_who, summary=p.summary, steps=len(p.steps)
        )
        for p in service.load_all().values()
    ]


@router.get("/paths/{path_id}")
async def get_path(path_id: str, session: SessionDep) -> PathOut:
    path = service.load_all().get(path_id)
    if path is None:
        raise HTTPException(404, "Path not found")
    total, counts = await service.skill_demand(session)

    def percent(skill: str) -> int | None:
        if total < service.MIN_LISTINGS:
            return None  # too few listings for a percentage to mean anything
        return round(100 * counts.get(skill, 0) / total)

    return PathOut(
        id=path.id,
        title=path.title,
        for_who=path.for_who,
        summary=path.summary,
        listings_counted=total,
        steps=[
            StepOut(
                id=s.id,
                title=s.title,
                why=s.why,
                skills=s.skills,
                demand={skill: percent(skill) for skill in s.skills},
                resources=[{"title": r.title, "url": str(r.url)} for r in s.resources],
                project=s.project,
            )
            for s in path.steps
        ],
    )
