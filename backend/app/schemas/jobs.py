import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from app.services.companies import HiringGuide
from app.services.matching.effort import Effort, effort_for


class AlsoOn(BaseModel):
    source: str
    url: str


class SignalBrief(BaseModel):
    """Why this company is probably hiring now: a funding round or a "Who is hiring?" post."""

    model_config = ConfigDict(from_attributes=True)

    kind: str
    title: str
    url: str
    source: str
    amount: str
    published_at: datetime


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source: str
    url: str
    apply_url: str
    apply_kind: str
    company: str
    role: str
    location: str
    workplace: str
    job_type: str
    level: str = ""  # intern | entry | mid | senior, or "" when the listing doesn't say
    stipend_text: str
    stipend_min: int | None
    stipend_max: int | None
    duration_months: int | None
    skills: list[str]
    posted_at: datetime | None
    deadline: datetime | None
    first_seen: datetime
    status: str
    flags: list[str]
    also_on: list[AlsoOn] = []
    signal: SignalBrief | None = None

    @field_validator("level", mode="before")
    @classmethod
    def _unset_level(cls, value: str | None) -> str:
        # A job not yet saved has no column default applied.
        return value or ""

    @computed_field  # type: ignore[prop-decorator]
    @property
    def effort(self) -> Effort:
        return effort_for(self.source, self.apply_kind, self.apply_url)


class JobDetail(JobOut):
    description: str
    hiring: HiringGuide | None = None  # how the company says it hires, if we have it


class JobPage(BaseModel):
    items: list[JobOut]
    total: int
    page: int
    page_size: int
    # When the student last opened the Jobs page, and how many open jobs appeared since.
    seen_at: datetime | None = None
    new_count: int = 0


class SourceOut(BaseModel):
    name: str
    display_name: str
    homepage: str
    apply_capability: str
    uses_boards: bool
    terms_note: str
    enabled: bool
    last_run_at: datetime | None
    last_success_at: datetime | None
    paused_until: datetime | None
    last_error: str
    open_jobs: int
    last_run: dict[str, int | str] | None


class SourceUpdate(BaseModel):
    enabled: bool


class BoardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    token: str
    company: str
    enabled: bool
    job_count: int
    last_error: str


class BoardIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Literal[
        "greenhouse", "lever", "ashby", "smartrecruiters", "recruitee", "workable", "breezy"
    ]
    token: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$")
    company: str = Field(default="", max_length=200)


class BoardUpdate(BaseModel):
    enabled: bool


class Understood(BaseModel):
    """What a plain-words question was read as (`services/ask.py`): the filters to apply, the
    words left to search for, and a plain sentence saying so."""

    q: str = ""  # the words still searched for
    job_type: str = ""
    workplace: str = ""
    location: str = ""
    min_stipend: int | None = None  # ₹ a month
    max_years: int | None = None
    max_age_days: int | None = None
    paid_only: bool = False
    summary: str = ""  # "Showing “react” internships in Pune paying ₹20,000+ a month."
    fixed: list[str] = []  # spelling read differently: "banglore → Bangalore"
    relaxed: list[str] = []  # filters dropped so the page isn't empty
    note: str = ""  # why, in a sentence, or that "near me" had no city to use
    total: int = 0
    used_ai: bool = False
