"""Effort labels, the keyword cut-off and role wording."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Job
from app.schemas.jobs import JobOut
from app.services.matching.effort import RANK, effort_for, effort_rank_sql
from app.services.matching.keywords import role_similarity
from app.services.matching.visibility import keyword_cutoff
from tests.matching_helpers import make_job

CASES = [
    ("greenhouse", "ats_form", "https://job-boards.greenhouse.io/stripe/jobs/1", "no_account"),
    ("careerlift", "ats_form", "https://jobs.lever.co/cred/abc", "no_account"),
    ("careerlift", "ats_form", "https://docs.google.com/forms/d/e/1/viewform", "no_account"),
    ("careerlift", "external", "https://forms.gle/xyz", "no_account"),
    ("careerlift", "email", "mailto:jobs@acme.in", "email"),
    ("internshala", "portal", "https://internshala.com/internship/detail/x", "internshala_account"),
    ("careerlift", "portal", "https://internshala.com/internship/detail/x", "internshala_account"),
    ("careerlift", "portal", "https://www.naukri.com/job-listings-x", "portal_account"),
    ("careerlift", "ats_form", "https://x.myworkdayjobs.com/en/jobs/1", "company_account"),
    ("careerlift", "external", "https://hdjq.fa.us2.oraclecloud.com/hcmUI/1", "company_account"),
    ("careerlift", "external", "https://jobs.citi.com/job/1", "company_account"),
    ("careerlift", "external", "", "unknown"),
]  # fmt: skip


@pytest.mark.parametrize(("source", "kind", "url", "expected"), CASES)
def test_effort_labels(source: str, kind: str, url: str, expected: str) -> None:
    assert effort_for(source, kind, url) == expected


async def test_job_output_carries_the_label() -> None:
    job = make_job(apply_url="https://job-boards.greenhouse.io/stripe/jobs/1")
    job.id, job.first_seen = uuid.uuid4(), datetime.now(UTC)
    assert JobOut.model_validate(job).model_dump()["effort"] == "no_account"


async def test_sql_ranking_matches_the_python_labels() -> None:
    async with SessionLocal() as session:
        for i, (source, kind, url, _) in enumerate(CASES):
            session.add(make_job(source=source, apply_kind=kind, apply_url=url,
                                 external_id=str(i), canonical_key=f"k{i}"))  # fmt: skip
        await session.commit()
        rows = (await session.execute(select(Job, effort_rank_sql()))).all()
    assert len(rows) == len(CASES)
    for job, rank in rows:
        assert rank == RANK[effort_for(job.source, job.apply_kind, job.apply_url)], job.apply_url


def test_keyword_cutoff_is_scaled_from_the_students_threshold() -> None:
    assert keyword_cutoff(65) == 46
    assert keyword_cutoff(80) == 56
    assert keyword_cutoff(0) == 0


@pytest.mark.parametrize(
    ("wanted", "title", "expected"),
    [
        ("Software Engineering Intern", "Software Engineer, Intern", 100),
        ("Software Developer Intern", "Software Engineer Intern", 100),
        ("Backend Developer", "Backend Engineer", 100),
        ("Data Analyst", "Data Analytics Intern", 100),
        ("Data Analyst", "Data Scientist", 50),
        ("Backend Developer", "Marketing Intern", 0),
    ],
)
def test_role_wording(wanted: str, title: str, expected: int) -> None:
    assert role_similarity(wanted, title) == expected
