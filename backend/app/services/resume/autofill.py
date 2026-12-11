"""Fill what the student would otherwise type, from what their resume already says.

Only blank fields are filled, so nothing the student entered is overwritten. These are
suggestions for the job search; what FindIntern may claim about them stays in `ProfileFacts`,
which they still confirm themselves.
"""

import json
import re
from datetime import UTC, date, datetime
from typing import Any

from app.schemas.preferences import PreferencesData
from app.schemas.profile import ExtractionResult, ProfileFacts
from app.services.career import (
    EXPERIENCED_FROM,
    NOT_EMPLOYMENT,
    current_job,
    graduation_year,
    is_job,
    years_of_experience,
)

__all__ = ["fill_preferences", "graduation_year", "job_types_for", "suggest_roles"]

MAX_ROLES = 5
MAX_KEYWORDS = 10

_ROLE_HINTS: list[tuple[str, set[str]]] = [
    ("Machine Learning Intern", {"machine learning", "deep learning", "pytorch", "tensorflow",
                                 "keras", "scikit-learn", "nlp", "llm", "opencv"}),
    ("Data Analyst Intern", {"data analysis", "pandas", "power bi", "tableau", "excel"}),
    ("Frontend Developer Intern", {"react", "next.js", "angular", "vue", "svelte"}),
    ("Backend Developer Intern", {"node.js", "express", "django", "flask", "fastapi",
                                  "spring boot", "postgresql", "mysql", "mongodb"}),
    ("Mobile App Developer Intern", {"flutter", "react native", "kotlin", "swift"}),
    ("DevOps Intern", {"kubernetes", "ci/cd", "github actions", "terraform"}),
]  # fmt: skip
_NOT_A_JOB = re.compile(r"\b(president|secretary|coordinator|head|founder|captain|lead)\b", re.I)
_PROGRAMMING = {"python", "java", "c++", "c", "c#", "go", "rust", "javascript", "typescript"}


def with_scheme(url: str) -> str:
    """Resumes usually write links as "github.com/asha"."""
    url = url.strip()
    return url if not url or re.match(r"https?://", url, re.I) else f"https://{url}"


def suggest_roles(facts: ProfileFacts) -> list[str]:
    """Roles a resume points to, from its job titles and skills."""
    have = {s.lower() for s in facts.skills}
    for project in facts.projects:
        have |= {t.lower() for t in project.tech}
    roles = [
        e.title
        for e in facts.experience
        if e.title and not _NOT_A_JOB.search(e.title) and not NOT_EMPLOYMENT.search(e.title)
    ]
    hinted = [role for role, skills in _ROLE_HINTS if have & skills]
    if {"Frontend Developer Intern", "Backend Developer Intern"} <= set(hinted):
        hinted.insert(0, "Full Stack Developer Intern")
    roles += hinted
    if not roles and have & _PROGRAMMING:
        roles.append("Software Engineer Intern")
    return list({r.lower(): r for r in roles}.values())[:MAX_ROLES]


FRESHER_WITHIN_MONTHS = 9
_INTERN_SUFFIX = re.compile(r"\s+intern(ship)?$", re.I)


def job_types_for(
    year: int | None, today: date | None = None, experience_years: int | None = None
) -> list[str]:
    """Full-time jobs only for people with a few years of work. Otherwise internships, plus
    full-time fresher jobs once graduation is close (classes end around June) or done."""
    if experience_years is not None and experience_years >= EXPERIENCED_FROM:
        return ["full_time"]
    if year is None:
        return ["internship"]
    today = today or datetime.now(UTC).date()
    months_left = (year - today.year) * 12 + (6 - today.month)
    return ["internship", "full_time"] if months_left <= FRESHER_WITHIN_MONTHS else ["internship"]


def plain_role(role: str) -> str:
    """ "Backend Developer Intern" -> "Backend Developer", which matches both kinds of job."""
    return _INTERN_SUFFIX.sub("", role.strip()) or role


def fill_preferences(current: dict[str, Any], extraction: ExtractionResult) -> dict[str, Any]:
    """The student's preferences with any blank suggested fields filled in."""
    prefs = PreferencesData.model_validate(current or {})
    facts = extraction.facts
    if prefs.graduation_year is None:
        prefs.graduation_year = graduation_year(facts)
    stored = current or {}
    if stored.get("experience_years") is None:
        prefs.experience_years = years_of_experience(facts)
    if "job_types" not in stored:
        # Never chosen yet (the stored dict has no key): decide from the resume.
        prefs.job_types = job_types_for(  # type: ignore[assignment]
            prefs.graduation_year, experience_years=prefs.experience_years
        )
    if not prefs.roles:
        roles = extraction.suggested_roles or suggest_roles(facts)
        if (prefs.experience_years or 0) >= EXPERIENCED_FROM:
            # Their own recent titles first: what they do now is what they look for next.
            jobs = [current_job(facts), *facts.experience]
            recent = list(dict.fromkeys(e.title for e in jobs if e and e.title and is_job(e)))
            roles = [*recent[:2], *roles]
        if "full_time" in prefs.job_types:
            roles = list({plain_role(r).lower(): plain_role(r) for r in roles}.values())
        # "Open Source Contributor" or "UI/UX Design Volunteer" isn't a job anyone hires for.
        roles = [r for r in roles if not NOT_EMPLOYMENT.search(r)]
        prefs.roles = roles[:MAX_ROLES]
    if not prefs.keywords:
        prefs.keywords = facts.skills[:MAX_KEYWORDS]
    return prefs.model_dump(mode="json")


def _canonical(value: Any) -> Any:
    """Facts in a form that ignores generated ids and list order."""
    if isinstance(value, dict):
        return {k: _canonical(v) for k, v in value.items() if k not in ("id", "summary")}
    if isinstance(value, list):
        return sorted((_canonical(v) for v in value), key=lambda v: json.dumps(v, sort_keys=True))
    return value


def same_facts(a: ProfileFacts, b: ProfileFacts) -> bool:
    return bool(_canonical(a.model_dump()) == _canonical(b.model_dump()))
