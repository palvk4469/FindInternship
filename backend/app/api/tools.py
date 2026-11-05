"""Public tools: paste text, get an answer. No login, nothing stored."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.ratelimit import limit
from app.services.matching.report import MAX_CHARS, build_report

router = APIRouter(prefix="/tools", tags=["tools"])


class MatchRequest(BaseModel):
    job: str = Field(min_length=1, max_length=MAX_CHARS * 2)
    resume: str = Field(min_length=1, max_length=MAX_CHARS * 2)


class MatchOut(BaseModel):
    job_terms: list[str]
    matched: list[str]
    missing: list[str]
    coverage: int | None
    resume_notes: list[str]
    advice: list[str]


@router.post("/match", dependencies=[Depends(limit("tools_match", per_ip=(30, 3600)))])
async def match(body: MatchRequest) -> MatchOut:
    report = build_report(body.job[:MAX_CHARS], body.resume[:MAX_CHARS])
    return MatchOut(**report.__dict__)
