"""Matches for a visitor who hasn't signed up: a resume (or LinkedIn's "Save to PDF") in, the
open jobs that fit out. Rules only, no AI, and nothing is stored: the visitor's browser keeps the
extracted profile and can bring it along after signing up.
"""

import asyncio
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Job
from app.schemas.preferences import PreferencesData
from app.schemas.profile import ExtractionResult
from app.services.career import EXPERIENCED_FROM, years_of_experience
from app.services.matching.eligibility import Eligibility, check_eligibility
from app.services.matching.engine import MAX_JOB_AGE, keyword_reasons
from app.services.matching.filters import hard_filter
from app.services.matching.keywords import keyword_score
from app.services.resume.autofill import fill_preferences, job_types_for

MAX_JOBS = 3000  # the newest open jobs; enough for a first look, quick to score
TOP = 15
MIN_SCORE = 30
_NUMBER = re.compile(r"\d")
LINKEDIN_PROFILE = re.compile(r"^(https?://)?([a-z]{2,3}\.)?linkedin\.com/in/[\w\-%.]{2,100}/?$",
                              re.I)  # fmt: skip


@dataclass
class TryMatch:
    job: Job
    score: int
    strengths: list[str]
    gaps: list[str]
    eligibility: Eligibility


@dataclass
class TryResult:
    prefs: PreferencesData
    matches: list[TryMatch] = field(default_factory=list)
    scanned: int = 0
    filtered: int = 0


def preferences_for(
    extraction: ExtractionResult, roles: list[str], city: str, graduation_year: int | None
) -> PreferencesData:
    prefs = PreferencesData.model_validate(fill_preferences({}, extraction))
    if roles:
        prefs.roles = roles[:5]
    if city:
        prefs.locations = [city]
    if graduation_year:
        prefs.graduation_year = graduation_year
        prefs.job_types = job_types_for(  # type: ignore[assignment]
            graduation_year, experience_years=prefs.experience_years
        )
    return prefs


def profile_tips(extraction: ExtractionResult) -> list[str]:
    """What would make this profile match (and read) better. Only things the student can fix."""
    facts, links = extraction.facts, extraction.contact.links
    working = (years_of_experience(facts) or 0) >= EXPERIENCED_FROM
    tips: list[str] = []
    if len(facts.skills) < 5:
        tips.append("List your skills in one place (languages, frameworks, tools): matching "
                    "reads them first.")  # fmt: skip
    if working:
        if not any(_NUMBER.search(" ".join(b.text for b in e.bullets)) for e in facts.experience):
            tips.append("Put a result with a number in your job bullets (revenue, latency, "
                        "users, time saved): it's what hiring managers look for.")  # fmt: skip
    elif not facts.projects:
        tips.append("Add 2–3 projects. For students, projects count as much as experience.")
    elif not any(_NUMBER.search(" ".join(b.text for b in p.bullets)) for p in facts.projects):
        tips.append("Put a number in your project bullets (users, speed-up, accuracy): founders "
                    "notice results, not tasks.")  # fmt: skip
    if not links.github and not links.portfolio:
        tips.append("Add a GitHub or portfolio link so people can see your work.")
    if not facts.education and not working:
        tips.append("Add your degree, college and graduation year: many listings filter by batch.")
    return tips


def _score(jobs: list[Job], facts: ExtractionResult, prefs: PreferencesData) -> TryResult:
    result = TryResult(prefs=prefs, scanned=len(jobs))
    found: list[TryMatch] = []
    for job in jobs:
        if hard_filter(job, prefs):
            result.filtered += 1
            continue
        kw = keyword_score(job, facts.facts, prefs, [])
        if kw.score < MIN_SCORE:
            continue
        eligibility = check_eligibility(job.description, facts.facts, prefs)
        if eligibility.status == "no":
            result.filtered += 1
            continue
        reasons = keyword_reasons(kw)
        strengths = cast(list[str], reasons["strengths"])
        gaps = cast(list[str], reasons["gaps"])
        found.append(TryMatch(job, kw.score, strengths, gaps, eligibility))
    found.sort(key=lambda m: (-m.score, -(m.job.first_seen.timestamp())))
    result.matches = found[:TOP]
    return result


async def find_matches(
    session: AsyncSession, extraction: ExtractionResult, prefs: PreferencesData, now: datetime
) -> TryResult:
    jobs = list(
        await session.scalars(
            select(Job)
            .where(
                Job.status == "open",
                Job.duplicate_of.is_(None),
                Job.job_type.in_(prefs.job_types),
                func.coalesce(Job.posted_at, Job.first_seen) > now - MAX_JOB_AGE,
            )
            .order_by(Job.first_seen.desc())
            .limit(MAX_JOBS)
        )
    )
    # Scoring is plain CPU work on loaded rows: keep it off the event loop.
    return await asyncio.to_thread(_score, jobs, extraction, prefs)
