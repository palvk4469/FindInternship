"""Hard filters: a job either passes or gets one reason code explaining why it was left out."""

import re
from typing import Any, Protocol

from app.models import Job
from app.schemas.preferences import PreferencesData
from app.services.matching.geo import onsite_ok, remote_ok
from app.sources.normalize import LEVEL_FLOOR_YEARS, level_of, min_years_of, normalize_company

REASONS = {
    "job_type": "Not a job type you want",
    "remote_region": "Remote, but only for other countries",
    "location": "Not in your locations",
    "workplace": "Remote/on-site setting doesn't match",
    "unpaid": "Unpaid",
    "stipend": "Pays less than your minimum",
    "excluded_company": "Company you excluded",
    "excluded_keyword": "Contains a keyword you excluded",
    "batch": "For a different graduation year",
    "duration": "Longer than you want",
    "risky": "Looks risky (fees, commission-only or similar)",
    "experience": "Asks for more experience than you have",
}

BLOCKING_FLAGS = {"fee_required", "mlm", "commission_only", "messaging_only", "implausible_pay"}

_YEAR = r"20\d\d"
_BATCH = re.compile(
    rf"(?:batch(?:es)?|graduat\w*(?:\s+in|\s+year)?|pass(?:ing)?[\s-]?outs?|pass(?:ing)?\s+out\s+in|"
    rf"class\s+of|year\s+of\s+passing)\s*(?:of|:|-|in)?\s*((?:{_YEAR}(?:\s*(?:,|/|&|and|or|-|to)\s*)?)+)"
    rf"|((?:{_YEAR}(?:\s*(?:,|/|&|and|or|-)\s*)?)+)\s*(?:batch|pass[\s-]?outs?|graduates)",
    re.I,
)


def batch_years(text: str) -> set[int]:
    years: set[int] = set()
    for m in _BATCH.finditer(text):
        chunk = m.group(1) or m.group(2) or ""
        found = [int(y) for y in re.findall(_YEAR, chunk)]
        if len(found) == 2 and re.search(rf"{found[0]}\s*(?:-|to)\s*{found[1]}", chunk):
            found = list(range(found[0], found[1] + 1))  # "2024-2026 batch"
        years.update(found)
    return years


def job_level(job: Job) -> str:
    """The stored level, or worked out now for a listing stored before levels were."""
    return job.level or level_of(job.role, job.description, job.job_type)


def years_asked(job: Job) -> int | None:
    """Years of experience a job asks for: what it says, else what its level usually means.
    None when it says neither, and for internships."""
    if job.job_type == "internship":
        return None
    if job.min_years is not None:
        return job.min_years
    if (said := min_years_of(job.role, job.description, job.job_type)) is not None:
        return said  # stored before min_years was
    return LEVEL_FLOOR_YEARS.get(job_level(job))


# A job asking for one year more than someone has is still worth a look; two is not.
STRETCH_YEARS = 1


class JobColumns(Protocol):
    """The short columns `column_reason` reads: a Job, or a row of just these."""

    job_type: str
    flags: list[Any]
    workplace: str
    location: str
    stipend_min: int | None
    stipend_max: int | None
    company: str


# Loaded on their own first, so most jobs are ruled out without reading their description.
COLUMNS = (Job.id, Job.job_type, Job.flags, Job.workplace, Job.location, Job.stipend_min,
           Job.stipend_max, Job.company)  # fmt: skip


def hard_filter(job: Job, prefs: PreferencesData) -> str | None:
    """Return a REASONS key if the job should be left out, else None."""
    return column_reason(job, prefs) or text_reason(job, prefs)


def column_reason(job: JobColumns, prefs: PreferencesData) -> str | None:
    """The checks that come first and need only short columns. Together with `text_reason`,
    in this order, it is `hard_filter`, so the reason given is the same either way."""
    if job.job_type not in prefs.job_types:
        return "job_type"
    if any(flag in BLOCKING_FLAGS for flag in job.flags):
        return "risky"
    if job.workplace == "remote":
        if not prefs.remote_ok:
            return "workplace"
        if not remote_ok(job.location, prefs.country):
            return "remote_region"
    else:
        if not prefs.onsite_ok and job.workplace in ("onsite", "hybrid"):
            return "workplace"
        if not onsite_ok(job.location, prefs.country, prefs.locations):
            return "location"
    if job.stipend_min == 0 and (prefs.paid_only or prefs.min_stipend):
        return "unpaid"
    if prefs.min_stipend and job.stipend_max is not None and job.stipend_max < prefs.min_stipend:
        return "stipend"
    company = normalize_company(job.company)
    if any(normalize_company(c) == company for c in prefs.excluded_companies):
        return "excluded_company"
    return None


def text_reason(job: Job, prefs: PreferencesData) -> str | None:
    """The rest of `hard_filter`, which reads the description."""
    text = f"{job.role}\n{job.description}".lower()
    if any(re.search(rf"\b{re.escape(k.lower())}\b", text) for k in prefs.excluded_keywords):
        return "excluded_keyword"
    if prefs.graduation_year:
        years = batch_years(job.description)
        if years and prefs.graduation_year not in years:
            return "batch"
    if (
        prefs.max_duration_months
        and job.duration_months
        and job.duration_months > prefs.max_duration_months
    ):
        return "duration"
    asked = years_asked(job)
    if asked is not None and asked > (prefs.experience_years or 0) + STRETCH_YEARS:
        return "experience"
    return None
