import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.jobs import JobOut


class MatchAssessment(BaseModel):
    """What the LLM returns for one job."""

    model_config = ConfigDict(extra="forbid")

    score: int = Field(ge=0, le=100)
    summary: str
    strengths: list[str]
    gaps: list[str]
    eligible: bool
    eligibility_note: str
    best_resume_index: int


class MatchOut(BaseModel):
    id: uuid.UUID
    score: int
    keyword_score: int
    method: str
    reasons: dict[str, object]
    decision: str
    feedback: str = ""
    resume_id: uuid.UUID | None
    resume_label: str | None
    has_tailored: bool
    cover_letter: str = ""  # written ahead for sites the student applies on themselves
    application_id: uuid.UUID | None = None
    application_status: str | None = None
    has_guide: bool = False  # the company publishes how it hires
    updated_at: datetime
    job: JobOut


class MatchPage(BaseModel):
    items: list[MatchOut]
    total: int
    page: int
    page_size: int


class MatchRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    started_at: datetime
    finished_at: datetime | None
    considered: int
    passed: int
    llm_scored: int
    filtered: dict[str, int]
    error: str


class MatchStatus(BaseModel):
    last_run: MatchRunOut | None
    reasons: dict[str, str]
    counts: dict[str, int]
    facts_confirmed: bool
    llm_available: bool
    shared_ai_exhausted: bool = False
    using_own_key: bool = False


class FeedbackUpdate(BaseModel):
    feedback: Literal["useful", "not_useful", ""]


class DecisionUpdate(BaseModel):
    decision: Literal["new", "shortlisted", "dismissed"]
