import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TailoredBullet(_Strict):
    source_id: str  # id of the original bullet in ProfileFacts
    text: str


class TailoredItem(_Strict):
    source_id: str  # id of the experience / project in ProfileFacts
    bullets: list[TailoredBullet]


class TailoredContent(_Strict):
    """A resume for one job, expressed as references into the student's facts.

    Company names, titles, dates and grades are never part of this: the renderer takes them
    from the facts by id, so they can't be changed."""

    summary: str = ""
    skills: list[str] = Field(default_factory=list)
    experience: list[TailoredItem] = Field(default_factory=list)
    projects: list[TailoredItem] = Field(default_factory=list)
    education_ids: list[str] = Field(default_factory=list)
    achievement_ids: list[str] = Field(default_factory=list)
    certification_ids: list[str] = Field(default_factory=list)


class TailorOutput(_Strict):
    """What the LLM returns."""

    content: TailoredContent
    cover_letter_paragraphs: list[str]


class GuardIssue(BaseModel):
    where: str
    problem: str
    action: str


class AtsCheckOut(BaseModel):
    label: str
    ok: bool
    tip: str = ""


class AtsReportOut(BaseModel):
    """How an applicant tracking system is likely to read the PDF (see services/resume/ats.py)."""

    score: int
    keyword_score: int | None
    title_score: int
    matched: list[str]
    missing: list[str]  # the listing asks for these and they aren't in the student's facts
    added: list[str]  # the student's own skills FindIntern added because the job asks for them
    checks: list[AtsCheckOut]


class TailoredOut(BaseModel):
    id: uuid.UUID
    method: str
    content: TailoredContent
    cover_letter: str
    issues: list[GuardIssue]
    ats: AtsReportOut | None = None  # None for resumes tailored before the check existed
    pdf_ready: bool
    stale: bool  # facts changed since this was generated
    updated_at: datetime


class CoverLetterUpdate(_Strict):
    cover_letter: str = Field(min_length=20, max_length=5000)
