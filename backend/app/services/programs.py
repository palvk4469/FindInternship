"""Programs that pay students to learn, from `content/programs.json`.

The file only holds what each program's own site states, with the date it was checked. A
program that hasn't been checked for a year is hidden rather than shown with stale dates.
"""

import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

STALE_AFTER = timedelta(days=365)
_FILE = Path(__file__).resolve().parents[1] / "content" / "programs.json"


class Program(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    name: str
    url: HttpUrl
    kind: str
    what: str
    eligibility: str
    stipend: str
    length: str
    applications: str
    open_months: list[int] = Field(default_factory=list)  # months (1-12) applications open
    last_verified: date

    @field_validator("open_months")
    @classmethod
    def _months(cls, months: list[int]) -> list[int]:
        if any(not 1 <= m <= 12 for m in months):
            raise ValueError("open_months must be between 1 and 12")
        return months


class ProgramFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str
    programs: list[Program]


@lru_cache
def load() -> ProgramFile:
    return ProgramFile.model_validate(json.loads(_FILE.read_text(encoding="utf-8")))


def current(today: date) -> list[Program]:
    return [p for p in load().programs if today - p.last_verified <= STALE_AFTER]


def opening_soon(today: date, days: int = 30) -> list[Program]:
    """Programs with a known application month starting within `days`. Programs whose months
    aren't known never appear here, since guessing a date would mislead."""
    soon = []
    for program in current(today):
        for month in program.open_months:
            start = date(today.year if month >= today.month else today.year + 1, month, 1)
            if 0 <= (start - today).days <= days:
                soon.append(program)
                break
    return soon


REMIND_BEFORE = 7  # days before the first day of an opening month


def next_opening(program: Program, today: date) -> date | None:
    """The first day of the program's next opening month, if it's within `REMIND_BEFORE`
    days or already started this month."""
    months = set(program.open_months)
    # Only the first month of each run: November to January is one opening, not three.
    firsts = sorted(m for m in months if (m - 2) % 12 + 1 not in months)
    for month in firsts:
        start = date(today.year if month >= today.month else today.year + 1, month, 1)
        if start.month == today.month and start.year == today.year:
            return start
        if 0 <= (start - today).days <= REMIND_BEFORE:
            return start
    return None
