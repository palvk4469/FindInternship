"""Hard filters: a job either passes or gets one reason code explaining why it was left out."""

import re

from app.models import Job
from app.schemas.preferences import PreferencesData
from app.services.matching.geo import onsite_ok, remote_ok
from app.sources.normalize import normalize_company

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
    "experience": "Needs more experience than a student has",
}

BLOCKING_FLAGS = {"fee_required", "mlm", "commission_only", "messaging_only", "implausible_pay"}

_YEAR = r"20\d\d"
_BATCH = re.compile(
    rf"(?:batch(?:es)?|graduat\w*(?:\s+in|\s+year)?|pass(?:ing)?[\s-]?outs?|pass(?:ing)?\s+out\s+in|"
    rf"class\s+of|year\s+of\s+passing)\s*(?:of|:|-|in)?\s*((?:{_YEAR}(?:\s*(?:,|/|&|and|or|-|to)\s*)?)+)"
    rf"|((?:{_YEAR}(?:\s*(?:,|/|&|and|or|-)\s*)?)+)\s*(?:batch|pass[\s-]?outs?|graduates)",
    re.I,
)
_EXPERIENCE = re.compile(r"\b(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)\b[^.\n]{0,40}"
                         r"\b(?:experience|exp)\b", re.I)  # fmt: skip
_SENIOR = re.compile(r"\b(senior|sr\.?|staff|principal|lead|manager|director|head|vp|architect)\b",
                     re.I)  # fmt: skip


def batch_years(text: str) -> set[int]:
    years: set[int] = set()
    for m in _BATCH.finditer(text):
        chunk = m.group(1) or m.group(2) or ""
        found = [int(y) for y in re.findall(_YEAR, chunk)]
        if len(found) == 2 and re.search(rf"{found[0]}\s*(?:-|to)\s*{found[1]}", chunk):
            found = list(range(found[0], found[1] + 1))  # "2024-2026 batch"
        years.update(found)
    return years


_ABOUT_COMPANY = re.compile(r"\b(we|we've|our|company|founded|over the (past|last)|since)\b", re.I)


def required_years(text: str) -> int:
    """Years of experience the listing asks for ("3+ years of experience"), ignoring
    statements about the company itself ("we have 10 years of experience")."""
    years = 0
    for m in _EXPERIENCE.finditer(text):
        if _ABOUT_COMPANY.search(text[max(0, m.start() - 30) : m.start()]):
            continue
        years = max(years, int(m.group(1)))
    return years


def hard_filter(job: Job, prefs: PreferencesData) -> str | None:
    """Return a REASONS key if the job should be left out, else None."""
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
    if job.job_type != "internship" and (
        required_years(job.description) >= 2 or _SENIOR.search(job.role)
    ):
        return "experience"
    return None
