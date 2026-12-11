"""Where someone is in their career, read from their resume: still studying, a fresher, or
experienced. Matching, form answers, emails and interview prep all speak to that stage, so a
person with ten years of experience isn't written to like a graduate, and nobody is asked.
"""

import re
from datetime import UTC, date, datetime
from typing import Literal

from app.schemas.preferences import PreferencesData
from app.schemas.profile import Experience, ProfileFacts
from app.sources.normalize import INTERN_TITLE, required_years

Stage = Literal["student", "fresher", "experienced"]
EXPERIENCED_FROM = 2  # years

_MONTHS = {
    m: i + 1
    for i, m in enumerate(
        ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
    )
}
_NOW = re.compile(r"\b(present|current(ly)?|now|ongoing|till date|to date|today)\b", re.I)
_MONTH_YEAR = re.compile(r"\b([a-z]{3})[a-z]*\.?[\s,'-]*((?:19|20)\d\d)\b", re.I)
_NUMERIC = re.compile(
    r"\b(\d{1,2})\s*[/.-]\s*((?:19|20)\d\d)\b|\b((?:19|20)\d\d)\s*[/.-]\s*(\d{1,2})\b"
)
_YEAR = re.compile(r"\b((?:19|20)\d\d)\b")
# Positions held in college clubs and societies rather than jobs.
_NOT_A_JOB = re.compile(r"\b(president|secretary|coordinator|captain|volunteer|member)\b", re.I)
# Unpaid roles, wherever they were: open source, papers, volunteering, campus programs.
NOT_EMPLOYMENT = re.compile(
    r"\b(volunteer(ing)?|contributor|co-?author|ambassador|participant|mentee|attendee)\b", re.I
)


def parse_month(text: str, today: date | None = None) -> tuple[int, int] | None:
    """(year, month) for "Jun 2025", "June, 2025", "06/2025", "2025-06" or "2025" (January),
    and today for "Present". None when it isn't a date."""
    text = text.strip()
    if not text:
        return None
    if _NOW.search(text):
        today = today or datetime.now(UTC).date()
        return today.year, today.month
    if (m := _MONTH_YEAR.search(text)) and m.group(1).lower() in _MONTHS:
        return int(m.group(2)), _MONTHS[m.group(1).lower()]
    if m := _NUMERIC.search(text):
        month, year = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        if 1 <= int(month) <= 12:
            return int(year), int(month)
    if m := _YEAR.search(text):
        return int(m.group(1)), 1
    return None


def is_job(e: Experience) -> bool:
    """Paid work: not an internship, a club role or unpaid work (volunteering, open source)."""
    return (
        not INTERN_TITLE.search(e.title)
        and not NOT_EMPLOYMENT.search(e.title)
        and not (_NOT_A_JOB.search(e.title) and not e.company.strip())
    )


def years_of_experience(facts: ProfileFacts, today: date | None = None) -> int | None:
    """Whole years of work, with overlapping jobs counted once and internships left out. Falls
    back to what the resume says ("5+ years of experience"). None when it can't tell; 0 when
    the resume has no jobs at all."""
    today = today or datetime.now(UTC).date()
    jobs = [e for e in facts.experience if is_job(e)]
    spans: list[tuple[int, int]] = []
    for e in jobs:
        start = parse_month(e.start, today)
        end = parse_month(e.end, today) if e.end.strip() else (today.year, today.month)
        if start and end:
            a, b = start[0] * 12 + start[1], end[0] * 12 + end[1]
            if a <= b <= today.year * 12 + today.month:
                spans.append((a, b))
    if spans:
        months, cur_a, cur_b = 0, *sorted(spans)[0]
        for a, b in sorted(spans)[1:]:
            if a > cur_b:
                months += cur_b - cur_a
                cur_a, cur_b = a, b
            else:
                cur_b = max(cur_b, b)
        months += cur_b - cur_a
        return months // 12
    own_words = "\n".join([facts.summary, *(b.text for e in jobs for b in e.bullets)])
    if (said := required_years(own_words)) is not None:
        return said
    return 0 if not jobs else None


def graduation_year(facts: ProfileFacts) -> int | None:
    """The latest year any education entry ends, which skips class 10 and 12."""
    years = [int(m.group(0)) for e in facts.education if (m := re.search(r"(?:19|20)\d\d", e.end))]
    return max(years) if years else None


def experience(prefs: PreferencesData, facts: ProfileFacts) -> int:
    """The person's years: what they set, else what their resume shows."""
    if prefs.experience_years is not None:
        return prefs.experience_years
    return years_of_experience(facts) or 0


def stage(prefs: PreferencesData, facts: ProfileFacts, today: date | None = None) -> Stage:
    if experience(prefs, facts) >= EXPERIENCED_FROM:
        return "experienced"
    today = today or datetime.now(UTC).date()
    year = prefs.graduation_year or graduation_year(facts)
    # Classes end around June: still a student until then.
    return "student" if year is None or (year, 6) > (today.year, today.month) else "fresher"


def current_job(facts: ProfileFacts) -> Experience | None:
    """The job they hold now: one with no end date, or one ending "Present"."""
    for e in facts.experience:
        if is_job(e) and (not e.end.strip() or _NOW.search(e.end)):
            return e
    return None


# How prompts and templates speak about the person at each stage.
WORDING: dict[Stage, dict[str, str]] = {
    "student": {"who": "a student", "after": "an internship or a first job",
                "newcomers": "interns"},
    "fresher": {"who": "a new graduate", "after": "a first full-time job",
                "newcomers": "new graduates"},
    "experienced": {"who": "an experienced professional", "after": "their next role",
                    "newcomers": "new joiners"},
}  # fmt: skip


def stage_of(facts: ProfileFacts) -> Stage:
    """The stage from the resume alone, where preferences aren't at hand (emails)."""
    return stage(PreferencesData(), facts)


def introduce(facts: ProfileFacts) -> str:
    """One line on who they are, for an email: their job now, or their degree."""
    years = years_of_experience(facts) or 0
    if years >= EXPERIENCED_FROM:
        job = current_job(facts) or next((e for e in facts.experience if is_job(e)), None)
        if job and job.title:
            where = f" at {job.company}" if job.company else ""
            if job is current_job(facts):
                article = "an" if job.title[:1].lower() in "aeiou" else "a"
                return f"I'm {article} {job.title}{where}, with {years} years of experience."
            at = f" at {job.company}" if job.company else ""
            return f"I have {years} years of experience, most recently as {job.title}{at}."
        return f"I have {years} years of experience."
    if not facts.education:
        return ""
    edu = facts.education[0]
    degree = " ".join(x for x in (edu.degree, edu.field) if x)
    if not degree:
        return ""
    if stage_of(facts) == "fresher":
        return f"I recently finished a {degree} at {edu.institution}."
    return f"I'm a {degree} student at {edu.institution}."
