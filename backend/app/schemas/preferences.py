from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

JobType = Literal["internship", "full_time", "part_time", "contract"]
ApplyMode = Literal["review", "auto_high_confidence"]


def _clean_list(values: list[str]) -> list[str]:
    seen: dict[str, str] = {}
    for v in values:
        v = " ".join(v.split())
        if v and v.lower() not in seen:
            seen[v.lower()] = v
    return list(seen.values())


def _default_job_types() -> list[JobType]:
    return ["internship"]


class PreferencesData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roles: list[str] = Field(default_factory=list, max_length=20)
    keywords: list[str] = Field(default_factory=list, max_length=50)
    excluded_keywords: list[str] = Field(default_factory=list, max_length=50)
    excluded_companies: list[str] = Field(default_factory=list, max_length=200)
    locations: list[str] = Field(default_factory=list, max_length=30)
    # Where the student can work: one country, several ("India, Singapore") or "Anywhere".
    # On-site jobs must be there (or in `locations`); remote jobs must be open to it.
    country: str = Field(default="India", max_length=200)
    remote_ok: bool = True
    onsite_ok: bool = True
    job_types: list[JobType] = Field(default_factory=_default_job_types, min_length=1)
    min_stipend: int | None = Field(default=None, ge=0)
    paid_only: bool = False
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    # Years of work, read from the resume and changeable; None means "work it out from it".
    experience_years: int | None = Field(default=None, ge=0, le=50)
    available_from: date | None = None
    max_duration_months: int | None = Field(default=None, ge=1, le=24)

    mode: ApplyMode = "review"
    score_threshold: int = Field(default=65, ge=0, le=100)
    auto_submit_score: int = Field(default=85, ge=0, le=100)
    daily_cap: int = Field(default=20, ge=1, le=50)
    per_source_daily_cap: int = Field(default=10, ge=1, le=50)
    company_cooldown_days: int = Field(default=30, ge=0, le=365)
    paused: bool = False

    @field_validator("roles", "keywords", "excluded_keywords", "excluded_companies", "locations")
    @classmethod
    def _dedupe(cls, v: list[str]) -> list[str]:
        return _clean_list(v)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if not (self.remote_ok or self.onsite_ok):
            raise ValueError("Allow at least one of remote or on-site work")
        if self.per_source_daily_cap > self.daily_cap:
            raise ValueError("per_source_daily_cap cannot exceed daily_cap")
        if self.auto_submit_score < self.score_threshold:
            raise ValueError("auto_submit_score must be at least score_threshold")
        return self
