"""Followed companies and saved searches: does a job fit one?

The rules mirror the Jobs page filters (`api/jobs.py`), so a saved search alerts on exactly the
jobs that the same search would list.
"""

from typing import Any

from app.models import Job, Watch
from app.services.places import CITY_NAMES, in_place
from app.services.search import kind_matches, read_query


def search_terms(query: str) -> list[str]:
    return read_query(query).terms


def passes_filters(job: Job, filters: dict[str, Any], query: str = "") -> bool:
    asked = read_query(query, filters.get("job_type") or "", filters.get("workplace") or "")
    if not kind_matches(job, asked.kind):
        return False
    if asked.workplace and job.workplace != asked.workplace:
        return False
    paid_only = filters.get("paid_only") or asked.paid_only
    if paid_only and job.stipend_min is not None and job.stipend_min <= 0:
        return False
    place = filters.get("location") or asked.location
    if place and not in_place(job.location or "", str(place)):
        return False
    max_years = filters.get("max_years")
    max_years = asked.max_years if max_years is None else max_years
    if max_years is not None and job.min_years is not None and job.min_years > max_years:
        return False
    min_stipend = filters.get("min_stipend") or asked.min_pay
    return not (min_stipend and (job.stipend_max is None or job.stipend_max < min_stipend))


def matches_watch(watch: Watch, job: Job) -> bool:
    if watch.company_norm and job.company_norm != watch.company_norm:
        return False
    if not passes_filters(job, watch.filters or {}, watch.query):
        return False
    terms = search_terms(watch.query)
    if not terms:
        return True
    text = " ".join((job.role, job.company, job.location, job.description)).lower()
    return all(term in text or in_place(job.location or "", term) for term in terms)


def describe(watch: Watch) -> str:
    """A short label, e.g. "Razorpay" or "“backend python”, remote internships"."""
    parts = []
    if watch.company:
        parts.append(watch.company)
    if watch.query:
        parts.append(f"“{watch.query}”")
    filters = watch.filters or {}
    extra = []
    if filters.get("workplace"):
        extra.append(str(filters["workplace"]).replace("onsite", "on-site"))
    if filters.get("job_type"):
        extra.append(
            {"internship": "internships", "full_time": "full-time jobs",
             "part_time": "part-time jobs", "contract": "contracts"}.get(
                str(filters["job_type"]), str(filters["job_type"])
            )
        )  # fmt: skip
    if filters.get("min_stipend"):
        extra.append(f"₹{int(filters['min_stipend']):,}+/month")
    if place := filters.get("location"):
        extra.append(f"in {CITY_NAMES.get(str(place), str(place))}")
    if filters.get("max_years") is not None:
        extra.append(f"asking ≤ {int(filters['max_years'])} yrs")
    if extra:
        parts.append(" ".join(extra))
    return ", ".join(parts) or "All new jobs"
