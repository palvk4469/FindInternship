"""Ask FindIntern in plain words: the rules, the API, and the never-empty page."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from pydantic import BaseModel

import app.services.ask as ask_module
from app.db import SessionLocal
from app.services.ask import describe, rupees
from app.services.understand import understand
from tests.matching_helpers import make_job


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("find me all react jobs near pune above 20k",
         {"terms": ["react"], "location": "pune", "min_pay": 20000}),
        ("data internships in bangalore 15k+ this week",
         {"terms": ["data"], "kind": "internship", "location": "bengaluru", "min_pay": 15000,
          "max_age_days": 7}),
        ("backend 10 lpa 2 years experience",
         {"terms": ["backend"], "min_pay": 83333, "max_years": 2}),
        ("remote fresher jobs posted today",
         {"terms": [], "kind": "fresher", "workplace": "remote", "max_age_days": 1}),
        ("c++ jobs in delhi ncr", {"terms": ["c++"], "location": "delhi-ncr"}),
        ("python developer new delhi",  # "new" is part of the city, not "new jobs"
         {"terms": ["python", "developer"], "location": "delhi-ncr", "max_age_days": None}),
        ("react jobs in banglore", {"terms": ["react"], "location": "bengaluru"}),
        ("pyhton intern", {"terms": ["python"], "kind": "internship"}),
        ("mujhe pune me 20k wali internship chahiye",
         {"terms": [], "kind": "internship", "location": "pune", "min_pay": 20000}),
        ("jobs near me with no experience", {"terms": [], "kind": "early", "near_me": True}),
        ("marketing internship stipend above ₹8,000 per month",
         {"terms": ["marketing"], "kind": "internship", "min_pay": 8000}),
        ("1 lakh per month jobs in mumbai", {"location": "mumbai", "min_pay": 100000}),
        ("java 3-5 years hyderabad 12 lpa",
         {"terms": ["java"], "location": "hyderabad", "min_pay": 100000, "max_years": 5}),
        ("ui ux designer internship last 3 days paid",
         {"terms": ["ui", "ux", "designer"], "max_age_days": 3, "paid_only": True}),
        ("2027 batch software engineer jobs", {"terms": ["2027", "software", "engineer"]}),
        ("jaipur sales jobs 25 hazar", {"terms": ["sales"], "location": "jaipur",
                                        "min_pay": 25000}),
        ("show me jobs", {"terms": [], "kind": "", "location": "", "min_pay": None}),
    ],
)  # fmt: skip
def test_sentences_become_filters(text: str, expected: dict[str, Any]) -> None:
    q = understand(text)
    for name, value in expected.items():
        assert getattr(q, "kind" if name == "kind" else name) == value, (text, name)


def test_a_typed_word_beats_the_page_default_but_not_the_other_way() -> None:
    assert understand("react internship", kind="full_time").kind == "internship"
    assert understand("react", kind="full_time").kind == "full_time"


def test_plain_sentences_and_rupees() -> None:
    assert rupees(150000) == "₹1,50,000" and rupees(20000) == "₹20,000" and rupees(900) == "₹900"
    from app.schemas.jobs import Understood

    u = Understood(q="react", job_type="internship", workplace="remote", location="pune",
                   min_stipend=20000, max_age_days=7)  # fmt: skip
    assert describe(u) == (
        "Showing remote “react” internships in Pune paying ₹20,000+ a month, "
        "posted in the last 7 days."
    )
    jobs = Understood(job_type="full_time", min_stipend=83333)
    assert "10 lakh a year" in describe(jobs)


async def _seed() -> None:
    now = datetime.now(UTC)
    async with SessionLocal() as s:
        s.add_all([
            make_job(external_id="1", url="https://e.com/1", canonical_key="1",
                     role="React Developer Intern", location="Pune", stipend_min=10000,
                     stipend_max=15000, description="React and TypeScript.", posted_at=now),
            make_job(external_id="2", url="https://e.com/2", canonical_key="2",
                     role="Data Analyst Intern", location="Bengaluru", stipend_min=20000,
                     stipend_max=25000, description="SQL and Excel.",
                     posted_at=now - timedelta(days=20)),
        ])  # fmt: skip
        await s.commit()


async def test_ask_reads_and_never_ends_empty(user_client: AsyncClient) -> None:
    await _seed()

    async def ask(text: str, **base: object) -> dict[str, Any]:
        resp = await user_client.get("/api/jobs/ask", params={"text": text, **base})
        assert resp.status_code == 200, resp.text
        return dict(resp.json())

    u = await ask("react internships in pune")
    assert (u["q"], u["job_type"], u["location"], u["total"]) == ("react", "internship", "pune", 1)
    assert u["summary"].startswith("Showing “react” internships in Pune")
    assert not u["relaxed"] and not u["note"]

    # Nothing pays ₹30k in Pune: the pay is dropped, and the page says so.
    u = await ask("react internship in pune above 30k")
    assert u["relaxed"] == ["min_stipend"] and u["min_stipend"] is None and u["total"] == 1
    assert "left out the pay" in u["note"]

    # Pay and city both have to go before anything fits.
    u = await ask("data internship in pune above 30k this week")
    assert u["relaxed"] == ["min_stipend", "max_age_days", "location"] and u["total"] == 1

    # Nothing at all: the question is kept as asked, with a hint.
    u = await ask("blockchain rust")
    assert u["total"] == 0 and u["q"] == "blockchain rust" and "fewer words" in u["note"]

    # The page's filters stay unless the question changes them.
    u = await ask("react", job_type="internship", location="pune")
    assert (u["job_type"], u["location"]) == ("internship", "pune")

    # Words left in the search box still work as filters on the list itself.
    page = await user_client.get("/api/jobs", params={"q": "intern in bangalore above 18k"})
    assert [j["role"] for j in page.json()["items"]] == ["Data Analyst Intern"]


async def test_near_me_uses_the_profile(user_client: AsyncClient) -> None:
    await _seed()
    u = (await user_client.get("/api/jobs/ask", params={"text": "internships near me"})).json()
    assert u["location"] == "" and "Add your city" in u["note"]
    await user_client.put("/api/profile", json={"location": "Bangalore, Karnataka"})
    u = (await user_client.get("/api/jobs/ask", params={"text": "internships near me"})).json()
    assert u["location"] == "bengaluru" and u["total"] == 1


async def test_ai_reads_only_long_unclear_questions_and_is_cached(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _seed()
    calls: list[str] = []

    class FakeLLM:
        name, model = "fake", "m"

        async def generate_json(self, *, system: str, prompt: str, schema: type[BaseModel]) -> Any:
            calls.append(prompt)
            return schema.model_validate({"keywords": ["data"], "city": "Bengaluru"})

    monkeypatch.setattr(ask_module, "llm_available", lambda _s: True)
    monkeypatch.setattr(ask_module, "get_llm", lambda _s: FakeLLM())
    ask_module._cache.clear()

    await user_client.get("/api/jobs/ask", params={"text": "react internship in pune"})
    assert calls == []  # the rules read it all
    text = "something analytical with numbers somewhere down south"
    u = (await user_client.get("/api/jobs/ask", params={"text": text})).json()
    assert u["used_ai"] and u["q"] == "data" and u["location"] == "bengaluru" and u["total"] == 1
    await user_client.get("/api/jobs/ask", params={"text": text})
    assert len(calls) == 1  # asked once, then remembered

    # The public page never asks AI.
    calls.clear()
    pub = (await user_client.get("/api/public/ask", params={"text": text + " again"})).json()
    assert calls == [] and not pub["used_ai"]


async def test_ai_failure_falls_back_to_the_rules(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services.llm import LLMError

    class Broken:
        name, model = "fake", "m"

        async def generate_json(self, **_: object) -> Any:
            raise LLMError("down")

    monkeypatch.setattr(ask_module, "llm_available", lambda _s: True)
    monkeypatch.setattr(ask_module, "get_llm", lambda _s: Broken())
    ask_module._cache.clear()
    u = (await user_client.get("/api/jobs/ask",
                               params={"text": "quirky unusual wording here please"})).json()  # fmt: skip
    assert not u["used_ai"] and u["q"]


async def test_examples_come_from_the_profile(user_client: AsyncClient) -> None:
    from tests.test_applications import setup

    await setup(user_client, smtp=False)
    await user_client.put("/api/profile", json={"location": "Pune"})
    shown = (await user_client.get("/api/jobs/ask/examples")).json()
    assert 3 <= len(shown) <= 5 and any("Pune" in e for e in shown)
    assert len({e.lower() for e in shown}) == len(shown)
    for text in shown:  # each one is a question the rules can read
        assert (await user_client.get("/api/jobs/ask", params={"text": text})).status_code == 200


def test_unknown_city_text_is_kept_as_typed() -> None:
    assert understand("jobs in jaipur").location == "jaipur"
    assert uuid  # (imported for the helpers above)
