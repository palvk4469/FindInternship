"""Full-time jobs a new graduate can get: levels, pay in lakh, the "Looking for" filter, plain
words in the search box, saved searches that agree with it, and the one-off backfill."""

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update

from app.appliers.answers import _expected_pay
from app.db import SessionLocal
from app.models import Job
from app.schemas.preferences import PreferencesData
from app.services.harvest import backfill_derived
from app.services.matching.filters import hard_filter
from app.services.search import read_query
from app.services.watches import passes_filters
from app.sources.normalize import level_of, parse_stipend, required_years, stipend_from_text
from tests.matching_helpers import make_job


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("₹10 lakh per annum", (83333, 83333)),
        ("₹6 lakhs/year", (50000, 50000)),
        ("₹ 6-8 LPA", (50000, 66666)),
        ("₹1 lakh per month", (100000, 100000)),
        ("₹ 15,000 /month", (15000, 15000)),
    ],
)
def test_pay_in_lakh_is_divided_once(text: str, expected: tuple[int, int]) -> None:
    assert parse_stipend(text) == expected


def test_ctc_in_lakh_from_a_description() -> None:
    assert stipend_from_text("CTC: ₹ 8 lakhs") == (66666, 66666)
    assert stipend_from_text("CTC: ₹ 6,00,000 per annum") == (50000, 50000)


@pytest.mark.parametrize(
    ("role", "description", "level"),
    [
        ("Senior Software Engineer", "", "senior"),
        ("Staff Engineer", "", "lead"),
        ("SDE II", "", "mid"),
        ("Associate Director", "", "lead"),
        ("Tech Lead", "", "senior"),
        ("Associate Product Manager", "", "entry"),
        ("SDE-1", "", "entry"),
        ("Software Engineer I", "", "entry"),
        ("Software Engineer, New Grad 2026", "", "entry"),
        ("Graduate Engineer", "", "entry"),
        ("Software Engineer", "8+ years building distributed systems", "lead"),
        ("Software Engineer", "3-5 years of experience in Python", "mid"),
        ("Software Engineer", "five years of experience", "senior"),
        ("Software Engineer", "Experience: 2 years", "mid"),
        ("Software Engineer", "Minimum 1 year of experience with Go", "entry"),
        ("Software Engineer", "We have 20 years of experience. 0-1 years of experience.", "entry"),
        ("Data Analyst", "Join our team.", ""),
        ("Complaints Analyst III", "", "senior"),
        ("Warehouse Associate III (2nd Shift)", "", "senior"),
        ("MID-LEVEL - SOFTWARE QUALITY ANALYST", "", "mid"),
        ("Associate Manager, Strategic Partnership", "", "senior"),
        ("Growth Management (Experience : 6-9 yrs)", "", "senior"),
        ("Software Engineer, New Grad", "", "entry"),
    ],
)
def test_level_of(role: str, description: str, level: str) -> None:
    assert level_of(role, description, "full_time") == level


def test_internships_are_always_intern_level() -> None:
    assert level_of("Senior Intern", "5+ years of experience", "internship") == "intern"
    assert required_years("We were founded 12 years ago.") is None


def test_matching_keeps_fresher_jobs_and_drops_experienced_ones() -> None:
    prefs = PreferencesData(job_types=["internship", "full_time"])
    keep = [make_job(job_type="full_time", role="Associate Product Manager", description=""),
            make_job(job_type="full_time", role="Backend Engineer", description="0-1 years."),
            make_job(job_type="full_time", role="Backend Engineer", level="entry")]  # fmt: skip
    drop = [make_job(job_type="full_time", role="Backend Engineer", level="mid"),
            make_job(job_type="full_time", role="Backend Engineer",
                     description="8+ years building APIs")]  # fmt: skip
    assert [hard_filter(j, prefs) for j in keep] == [None, None, None]
    assert [hard_filter(j, prefs) for j in drop] == ["experience", "experience"]


def test_search_words_become_filters() -> None:
    q = read_query("remote fresher react")
    assert (q.terms, q.kind, q.workplace) == (["react"], "fresher", "remote")
    q = read_query("data intern Bengaluru", kind="early")
    assert (q.terms, q.kind, q.location) == (["data"], "internship", "bengaluru")
    assert read_query("full-time backend").kind == "fresher"
    assert read_query("internal tools").terms == ["internal", "tools"]  # not "intern"
    assert read_query("intern or fresher").kind == "early"


async def _seed() -> None:
    now = datetime.now(UTC)
    async with SessionLocal() as s:
        for n, (role, job_type, level, workplace) in enumerate([
            ("Backend Intern", "internship", "intern", "onsite"),
            ("Backend Engineer, New Grad", "full_time", "entry", "remote"),
            ("Data Analyst", "full_time", "", "onsite"),
            ("Senior Backend Engineer", "full_time", "senior", "remote"),
        ]):  # fmt: skip
            s.add(make_job(external_id=str(n), url=f"https://example.com/{n}", role=role,
                           job_type=job_type, level=level, workplace=workplace,
                           canonical_key=f"k{n}", first_seen=now))  # fmt: skip
        await s.commit()


async def _roles(client: AsyncClient, **params: str) -> set[str]:
    page = (await client.get("/api/public/jobs", params=params)).json()
    return {j["role"] for j in page["items"]}


async def test_looking_for_on_the_public_directory(client: AsyncClient) -> None:
    await _seed()
    # "Data Analyst" doesn't say its level: a full-time job, but not called a fresher job.
    early = {"Backend Intern", "Backend Engineer, New Grad"}
    assert await _roles(client, job_type="early") == early
    assert await _roles(client, job_type="fresher") == {"Backend Engineer, New Grad"}
    assert await _roles(client, job_type="full_time") == {
        "Backend Engineer, New Grad",
        "Data Analyst",
        "Senior Backend Engineer",
    }
    assert await _roles(client, q="remote fresher backend") == {"Backend Engineer, New Grad"}
    assert await _roles(client, q="backend intern") == {"Backend Intern"}
    stats = (await client.get("/api/public/stats")).json()
    assert stats["internships"] == 1 and stats["fresher_jobs"] == 1


async def test_saved_searches_agree_with_the_list() -> None:
    await _seed()
    async with SessionLocal() as s:
        jobs = list(await s.scalars(select(Job)))
    for kind, query in (("early", ""), ("fresher", ""), ("", "remote fresher")):
        listed = {j.role for j in jobs if passes_filters(j, {"job_type": kind}, query)}
        want = {
            "early": {"Backend Intern", "Backend Engineer, New Grad"},
            "fresher": {"Backend Engineer, New Grad"},
            "": {"Backend Engineer, New Grad"},
        }[kind]
        assert listed == want, kind


async def test_backfill_sets_levels_and_fixes_lakh_pay() -> None:
    async with SessionLocal() as s:
        s.add_all([
            make_job(external_id="a", url="https://example.com/a", canonical_key="a",
                     role="Senior Engineer", job_type="full_time", level=""),
            make_job(external_id="b", url="https://example.com/b", canonical_key="b",
                     role="Software Engineer Intern", job_type="full_time", level=""),
            make_job(external_id="c", url="https://example.com/c", canonical_key="c",
                     role="Engineer", job_type="full_time", stipend_text="",
                     description="CTC: ₹ 12 lakh per annum", stipend_min=8333, stipend_max=8333),
        ])  # fmt: skip
        await s.commit()
        assert await backfill_derived(s, batch=2) == 3
        assert await backfill_derived(s, batch=2) == 0  # nothing left to change
        rows = {j.external_id: j for j in await s.scalars(select(Job))}
    assert rows["a"].level == "senior"
    assert (rows["b"].job_type, rows["b"].level) == ("internship", "intern")
    assert (rows["c"].stipend_min, rows["c"].level) == (100000, "")


def test_salary_questions_answer_in_lpa_for_jobs() -> None:
    assert _expected_pay(50000, "full_time") == "₹6.0 LPA (₹50,000 per month)"
    assert _expected_pay(15000, "internship") == "₹15,000 per month"
    assert _expected_pay(None, "full_time") == ""


async def test_matches_filter_by_kind(user_client: AsyncClient) -> None:
    from tests.test_applications import add_jobs, match_ids, setup

    user = await setup(user_client)
    async with SessionLocal() as s:
        await s.execute(update(Job).values(level=""))
        await s.commit()
    await add_jobs(make_job(role="Backend Developer Intern"),
                   make_job(role="Backend Developer", job_type="full_time", level="entry"))  # fmt: skip
    from app.models import Preferences

    async with SessionLocal() as s:
        prefs = await s.get(Preferences, user.id)
        assert prefs is not None
        prefs.data = {**prefs.data, "job_types": ["internship", "full_time"]}
        await s.commit()
    await match_ids(user)
    page = (await user_client.get("/api/matches", params={"job_type": "fresher"})).json()
    assert [m["job"]["role"] for m in page["items"]] == ["Backend Developer"]


async def test_matches_search_reads_like_the_jobs_search(user_client: AsyncClient) -> None:
    """Search words reach descriptions, and "remote" or "fresher" in the box work as filters."""
    from tests.test_applications import add_jobs, match_ids, setup

    user = await setup(user_client)
    await add_jobs(
        make_job(external_id="r1", url="https://example.com/r1", canonical_key="r1",
                 role="Backend Developer Intern", workplace="remote",
                 description="Python APIs, plus a little React on the admin site."),
        make_job(external_id="r2", url="https://example.com/r2", canonical_key="r2",
                 role="Backend Developer Intern", workplace="onsite",
                 description="Python APIs and React dashboards."),
    )  # fmt: skip
    await match_ids(user)

    async def roles(q: str) -> list[str]:
        page = (await user_client.get("/api/matches", params={"q": q})).json()
        return [m["job"]["workplace"] for m in page["items"]]

    assert sorted(await roles("react")) == ["onsite", "remote"]  # found in the description
    assert await roles("react remote") == ["remote"]


def test_saved_search_city_and_experience() -> None:
    job = make_job(location="Gurugram, Haryana", job_type="full_time", min_years=3)
    assert passes_filters(job, {"location": "delhi-ncr"})
    assert not passes_filters(job, {"location": "bengaluru"})
    assert not passes_filters(job, {"max_years": 2})
    assert passes_filters(job, {"max_years": 3})
    assert passes_filters(make_job(min_years=None), {"max_years": 0})  # doesn't say: kept
