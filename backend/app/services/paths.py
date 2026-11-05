"""Career paths from `content/paths/*.json`, with how often each skill appears in the open
internships we track.

The paths are our own writing and are licensed CC BY-SA 4.0, like the rest of `content/`. They
link to free resources and never copy another site's text. Demand figures come from live
listings, so they stay true as the market changes.
"""

import json
import time
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Job
from app.services.resume.extract import KNOWN_SKILLS, mentions_term

_DIR = Path(__file__).resolve().parents[1] / "content" / "paths"
MIN_LISTINGS = 20  # below this a percentage would mislead
CACHE_SECONDS = 3600


class Resource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    url: HttpUrl


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    title: str
    why: str
    skills: list[str]
    resources: list[Resource] = Field(min_length=1)
    project: str


class CareerPath(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    title: str
    for_who: str
    summary: str
    steps: list[Step] = Field(min_length=1)


@lru_cache
def load_all() -> dict[str, CareerPath]:
    paths = [
        CareerPath.model_validate(json.loads(f.read_text("utf-8")))
        for f in sorted(_DIR.glob("*.json"))
    ]
    return {p.id: p for p in paths}


_cache: dict[str, object] = {"at": 0.0, "value": None}


async def skill_demand(session: AsyncSession) -> tuple[int, dict[str, int]]:
    """(technical internships counted, skill -> how many of them mention it), cached for an hour.
    "Technical" means the listing mentions at least one skill we know, so a marketing internship
    doesn't make Python look rarer than it is for developers."""
    now = time.monotonic()
    cached = _cache["value"]
    if cached is not None and now - float(_cache["at"]) < CACHE_SECONDS:  # type: ignore[arg-type]
        return cached  # type: ignore[return-value]
    jobs = await session.scalars(
        select(Job).where(
            Job.status == "open", Job.job_type == "internship", Job.duplicate_of.is_(None)
        )
    )
    counts = dict.fromkeys(KNOWN_SKILLS, 0)
    total = 0
    for job in jobs:
        text = f"{job.role}\n{' '.join(job.skills)}\n{job.description}"
        mentioned = [skill for skill in KNOWN_SKILLS if mentions_term(skill, text)]
        if not mentioned:
            continue
        total += 1
        for skill in mentioned:
            counts[skill] += 1
    value = (total, counts)
    _cache.update(at=now, value=value)
    return value


def reset_cache() -> None:
    _cache.update(at=0.0, value=None)
