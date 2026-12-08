"""How companies say they hire, from `content/companies.json`.

The file holds only what each company's own careers pages state, with links and the date they
were checked. A guide not checked for a year is hidden rather than shown out of date.
"""

import json
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from app.sources.normalize import normalize_company

STALE_AFTER = timedelta(days=365)
_FILE = Path(__file__).resolve().parents[1] / "content" / "companies.json"


class PrepLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    url: HttpUrl


class HiringGuide(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    name: str
    aliases: list[str]
    careers_url: HttpUrl
    students_url: HttpUrl | None = None
    stages: list[str]  # the rounds, in order
    asks: list[str]  # what the company says it looks for
    prepare: list[PrepLink]
    notes: list[str]
    sources: list[HttpUrl] = Field(min_length=1)
    last_verified: date

    @field_validator("students_url", mode="before")
    @classmethod
    def _blank(cls, value: str | None) -> str | None:
        return value or None


class GuideFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str
    companies: list[HiringGuide]


@lru_cache
def load() -> GuideFile:
    return GuideFile.model_validate(json.loads(_FILE.read_text(encoding="utf-8")))


@lru_cache
def _by_company() -> dict[str, HiringGuide]:
    return {normalize_company(alias): g for g in load().companies for alias in [g.name, *g.aliases]}


def guide_for(company_norm: str, today: date | None = None) -> HiringGuide | None:
    """The guide for a company, by its normalized name, if one is current."""
    guide = _by_company().get(company_norm)
    today = today or datetime.now(UTC).date()
    if guide is None or today - guide.last_verified > STALE_AFTER:
        return None
    return guide


def has_process(guide: HiringGuide | None) -> bool:
    """Whether a guide says more than where the careers page is."""
    return bool(guide and (guide.stages or guide.asks or guide.prepare))
