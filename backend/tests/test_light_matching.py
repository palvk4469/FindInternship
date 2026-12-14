"""Matching reads short columns first; the reason a job is left out must not change."""

import itertools

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Job
from app.schemas.preferences import PreferencesData
from app.services.matching.filters import COLUMNS, column_reason, hard_filter, text_reason
from tests.matching_helpers import make_job

JOBS = [
    dict(job_type="internship", workplace="onsite", location="Pune", stipend_min=0,
         stipend_max=0, company="Acme", description="Only 2026 batch may apply."),
    dict(job_type="internship", workplace="remote", location="Remote - US", stipend_min=10000,
         stipend_max=15000, company="Globex", description="Must have PHP."),
    dict(job_type="full_time", workplace="onsite", location="Bengaluru", stipend_min=50000,
         stipend_max=80000, company="Initech", min_years=5, description="5+ years of Go and PHP."),
    dict(job_type="full_time", workplace="hybrid", location="Mumbai", stipend_min=None,
         stipend_max=None, company="Acme", level="entry", description="Freshers welcome."),
    dict(job_type="internship", workplace="onsite", location="Bengaluru", stipend_min=8000,
         stipend_max=8000, company="Umbrella", duration_months=12, flags=["fee_required"],
         description="PHP and Laravel, 2027 batch."),
]  # fmt: skip
PREFS = [
    dict(job_types=["internship"], locations=["Bengaluru"], min_stipend=10000),
    dict(job_types=["internship", "full_time"], remote_ok=False, excluded_companies=["Acme"]),
    dict(job_types=["full_time"], experience_years=2, excluded_keywords=["php"]),
    dict(job_types=["internship"], graduation_year=2027, max_duration_months=6, paid_only=True),
    dict(job_types=["internship", "full_time"], onsite_ok=False, country="Anywhere"),
]  # fmt: skip


async def test_two_passes_give_the_same_reason() -> None:
    async with SessionLocal() as s:
        for i, fields in enumerate(JOBS):
            s.add(make_job(external_id=str(i), url=f"https://e.com/{i}", canonical_key=str(i),
                           **fields))  # fmt: skip
        await s.commit()
        rows = {row.id: row for row in await s.execute(select(*COLUMNS))}
        jobs = list(await s.scalars(select(Job)))
    checked = 0
    for job, raw in itertools.product(jobs, PREFS):
        prefs = PreferencesData.model_validate(raw)
        two_pass = column_reason(rows[job.id], prefs) or text_reason(job, prefs)
        assert two_pass == hard_filter(job, prefs), (job.company, raw)
        checked += 1
    assert checked == len(JOBS) * len(PREFS)
    # The cases above reach both passes, so neither is idle.
    reasons = {hard_filter(j, PreferencesData.model_validate(p)) for j in jobs for p in PREFS}
    assert {"job_type", "location", "excluded_keyword"} <= reasons
