"""SmartRecruiters and Recruitee boards, and companies suggested by students."""

import json
from datetime import timedelta

import pytest
from httpx import AsyncClient

import app.api.sources
from app.services.mail import MemoryTransport
from app.sources import SOURCES
from app.sources.base import Board
from app.sources.boards import board_company, board_jobs
from tests.conftest import signup_verified
from tests.sources_helpers import default_routes, fixture, make_fetcher
from tests.test_harvest import NOW, add_board, harvest, jobs


async def test_smartrecruiters_keeps_student_roles_and_reads_new_details() -> None:
    await add_board("smartrecruiters", "ExampleCorp", "Example Corp")
    run = await harvest("smartrecruiters")
    assert (run.status, run.found, run.new) == ("ok", 2, 2)  # the principal role is left out
    intern, analyst = sorted(await jobs(), key=lambda j: j.role != "Software Engineering Intern")
    assert intern.job_type == "internship" and intern.city == "bangalore"
    assert intern.url.endswith("744000000000001-software-engineering-intern")
    assert "Python" in intern.description and intern.stipend_min == 40000
    assert intern.posted_at is not None and intern.company == "Example Corp"
    assert analyst.role == "Associate Data Analyst" and analyst.workplace == "hybrid"

    # Known postings are only touched: no detail requests the second time.
    log: list[str] = []
    from app.db import SessionLocal
    from app.services.harvest import run_source

    async with SessionLocal() as s, make_fetcher(log=log) as f:
        again = await run_source(s, "smartrecruiters", fetcher=f, now=NOW + timedelta(hours=2))
    assert (again.new, again.updated) == (0, 0)
    assert not [u for u in log if "/postings/" in u]


async def test_smartrecruiters_closes_removed_postings() -> None:
    await add_board("smartrecruiters", "ExampleCorp", "Example Corp")
    await harvest("smartrecruiters")
    data = json.loads(fixture("smartrecruiters/postings.json"))
    data["content"] = [p for p in data["content"] if p["id"] != "744000000000002"]
    data["totalFound"] = len(data["content"])
    routes = default_routes({"/postings?": data})
    for hours in (2, 4):
        await harvest("smartrecruiters", routes, now=NOW + timedelta(hours=hours))
    statuses = {j.role: j.status for j in await jobs()}
    assert statuses == {"Associate Data Analyst": "closed", "Software Engineering Intern": "open"}


def test_smartrecruiters_location_drops_empty_parts() -> None:
    from app.sources.smartrecruiters import _location

    assert _location({"fullLocation": "Bursa, , Türkiye"}) == ("Bursa, Türkiye", "")
    assert _location({"city": "Pune", "country": "India", "remote": True}) == (
        "Pune, India",
        "remote",
    )


def test_recruitee_parser() -> None:
    data = json.loads(fixture("recruitee/offers.json"))
    intern, sales = SOURCES["recruitee"].parse(Board("exampleorg", "Example Org"), data)  # type: ignore[attr-defined]
    assert intern.role == "Frontend Intern" and intern.job_type == "internship"
    assert intern.workplace == "remote" and "React" in intern.description
    assert intern.apply_url.endswith("/c/new") and intern.posted_at is not None
    assert "mailbox" not in json.dumps(intern.raw)
    assert sales.job_type == "full_time" and sales.deadline is not None


async def test_recruitee_harvest() -> None:
    await add_board("recruitee", "exampleorg", "Example Org")
    run = await harvest("recruitee")
    assert (run.status, run.found, run.new) == ("ok", 2, 2)


def test_board_response_helpers() -> None:
    sr = json.loads(fixture("smartrecruiters/postings.json"))
    rc = json.loads(fixture("recruitee/offers.json"))
    assert len(board_jobs(sr)) == 3 and board_company(board_jobs(sr)) == "Example Corp"
    assert len(board_jobs(rc)) == 2 and board_company(board_jobs(rc)) == "Example Org"
    assert board_jobs([{"id": 1}]) == [{"id": 1}] and board_jobs("nope") == []


async def test_admin_adds_smartrecruiters_board(
    client: AsyncClient, outbox: MemoryTransport, enqueued: list, monkeypatch: pytest.MonkeyPatch
) -> None:
    await signup_verified(client, outbox, "admin@example.com")
    routes = default_routes({"Nobody/postings": {"offset": 0, "limit": 100, "totalFound": 0,
                                                 "content": []}})  # fmt: skip

    class Fetcher:
        def __init__(self, **kw: object) -> None:
            self.inner = make_fetcher(routes)

        async def __aenter__(self):  # type: ignore[no-untyped-def]
            return self.inner

        async def __aexit__(self, *exc: object) -> None:
            await self.inner.__aexit__(*exc)

    monkeypatch.setattr(app.api.sources, "HttpFetcher", Fetcher)
    bad = await client.post("/api/boards", json={"provider": "smartrecruiters", "token": "Nobody"})
    assert bad.status_code == 422 and "case-sensitive" in bad.json()["detail"]
    ok = await client.post(
        "/api/boards", json={"provider": "smartrecruiters", "token": "ExampleCorp"}
    )
    assert ok.status_code == 201, ok.text
    assert ok.json()["company"] == "Example Corp" and ok.json()["job_count"] == 3


async def test_students_suggest_companies(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox, "admin@example.com")  # first account: admin
    await add_board("greenhouse", "stripe", "Stripe")
    await client.post("/api/auth/logout")

    await signup_verified(client, outbox, "a@example.com")
    ok = await client.post(
        "/api/suggestions", json={"company": "Zepto", "url": "https://zepto.example/careers"}
    )
    assert ok.status_code == 200 and "Zepto" in ok.json()["message"]
    await client.post("/api/suggestions", json={"company": "zepto"})  # same student: one row
    await client.post("/api/suggestions", json={"company": "Stripe Inc"})
    bad = await client.post("/api/suggestions", json={"company": "X", "url": "javascript:alert(1)"})
    assert bad.status_code == 422
    assert (await client.get("/api/suggestions")).status_code == 403
    await client.post("/api/auth/logout")

    await signup_verified(client, outbox, "b@example.com")
    await client.post("/api/suggestions", json={"company": "Zepto Pvt Ltd"})
    await client.post("/api/auth/logout")

    await client.post(
        "/api/auth/login", json={"email": "admin@example.com", "password": "correct horse battery"}
    )
    rows = (await client.get("/api/suggestions")).json()
    assert [(r["company"], r["votes"], r["tracked"]) for r in rows] == [
        ("Zepto", 2, False),
        ("Stripe Inc", 1, True),
    ]
    assert rows[0]["url"] == "https://zepto.example/careers"
    resp = await client.patch(f"/api/suggestions/{rows[0]['id']}", json={"status": "added"})
    assert resp.status_code == 200
    rows = (await client.get("/api/suggestions")).json()
    assert [r["status"] for r in rows] == ["new", "added"]  # handled ones go last
