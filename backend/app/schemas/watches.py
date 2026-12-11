import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.jobs import SignalBrief
from app.services.search import JobKind


class WatchFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_type: JobKind = ""
    workplace: Literal["", "remote", "hybrid", "onsite"] = ""
    paid_only: bool = False
    min_stipend: int | None = Field(default=None, ge=0, le=10_000_000)
    location: str = Field(default="", max_length=100)
    max_years: int | None = Field(default=None, ge=0, le=50)


class WatchIn(BaseModel):
    """Follow a company (`company`), save a search (`query` and/or `filters`), or both."""

    model_config = ConfigDict(extra="forbid")

    company: str = Field(default="", max_length=200)
    query: str = Field(default="", max_length=200)
    filters: WatchFilters = WatchFilters()


class WatchOut(BaseModel):
    id: uuid.UUID
    label: str
    company: str
    query: str
    filters: dict[str, Any]
    created_at: datetime
    open_jobs: int
    new_jobs: int  # first seen in the last 30 days
    # For a followed company: months it posted internships ("2026-08"), and the calendar
    # month(s) it does so every year, once seen in two different years ("August").
    history: list[str] = []
    usually_opens: str = ""
    signal: SignalBrief | None = None
