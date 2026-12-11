from datetime import UTC, datetime, timedelta

import httpx
import pytest
from httpx import AsyncClient

import app.api.sources
from app.db import SessionLocal
from app.services.harvest import run_source
from app.services.mail import MemoryTransport
from tests.conftest import signup_verified
from tests.matching_helpers import make_job
from tests.sources_helpers import make_fetcher


async def seed_jobs() -> None:
    async with SessionLocal() as s, make_fetcher() as f:
        await run_source(s, "internshala", fetcher=f)
    async with SessionLocal() as s, make_fetcher() as f:
        await run_source(s, "careerlift", fetcher=f)


async def test_list_and_filter_jobs(user_client: AsyncClient) -> None:
    await seed_jobs()
    page = (await user_client.get("/api/jobs")).json()
    assert page["total"] == 4 and len(page["items"]) == 4
    remote = (await user_client.get("/api/jobs", params={"workplace": "remote"})).json()
    assert [j["company"] for j in remote["items"]] == ["Acadza"]
    search = (await user_client.get("/api/jobs", params={"q": "marketing"})).json()
    assert search["total"] == 2
    paid = (await user_client.get("/api/jobs", params={"min_stipend": 25000})).json()
    assert {j["company"] for j in paid["items"]} == {"Acadza"}
    detail = (await user_client.get(f"/api/jobs/{remote['items'][0]['id']}")).json()
    assert "Acadza" in detail["description"]


async def test_jobs_require_login(client: AsyncClient) -> None:
    assert (await client.get("/api/jobs")).status_code == 401


async def test_jobs_sorting_freshness_and_status(user_client: AsyncClient) -> None:
    now = datetime.now(UTC)
    async with SessionLocal() as s:
        s.add_all(
            [
                make_job(
                    external_id="old-open",
                    company="Legacy Co",
                    posted_at=now - timedelta(days=45),
                    first_seen=now,
                    stipend_min=50000,
                    stipend_max=60000,
                    deadline=now + timedelta(days=10),
                ),
                make_job(
                    external_id="new-open",
                    company="Fresh Co",
                    posted_at=now - timedelta(days=2),
                    first_seen=now - timedelta(days=2),
                    stipend_min=20000,
                    stipend_max=25000,
                    deadline=now + timedelta(days=3),
                ),
                make_job(
                    external_id="closed-one",
                    company="Closed Co",
                    status="closed",
                    posted_at=now - timedelta(days=1),
                ),
            ]
        )
        await s.commit()

    newest = (await user_client.get("/api/jobs", params={"sort": "newest"})).json()
    assert [j["company"] for j in newest["items"]] == ["Fresh Co", "Legacy Co"]

    oldest = (await user_client.get("/api/jobs", params={"sort": "oldest"})).json()
    assert [j["company"] for j in oldest["items"]] == ["Legacy Co", "Fresh Co"]

    stipend = (await user_client.get("/api/jobs", params={"sort": "stipend"})).json()
    assert [j["company"] for j in stipend["items"]] == ["Legacy Co", "Fresh Co"]

    deadline = (await user_client.get("/api/jobs", params={"sort": "deadline"})).json()
    assert [j["company"] for j in deadline["items"]] == ["Fresh Co", "Legacy Co"]

    fresh_only = (
        await user_client.get("/api/jobs", params={"max_age_days": 30, "sort": "newest"})
    ).json()
    assert [j["company"] for j in fresh_only["items"]] == ["Fresh Co"]

    closed_only = (await user_client.get("/api/jobs", params={"status": "closed"})).json()
    assert [j["company"] for j in closed_only["items"]] == ["Closed Co"]

    all_statuses = (await user_client.get("/api/jobs", params={"status": "all"})).json()
    assert all_statuses["total"] == 3


async def test_sources_and_admin_rules(
    client: AsyncClient, outbox: MemoryTransport, enqueued: list, monkeypatch: pytest.MonkeyPatch
) -> None:
    await signup_verified(client, outbox, "admin@example.com")
    assert (await client.get("/api/auth/me")).json()["is_admin"] is True
    sources = (await client.get("/api/sources")).json()
    assert {s["name"] for s in sources} == {
        "greenhouse",
        "lever",
        "ashby",
        "smartrecruiters",
        "recruitee",
        "careerlift",
        "internshala",
        "workable",
        "breezy",
    }
    paused = {s["name"] for s in sources if not s["enabled"]}
    assert paused == {"careerlift"}  # off over its terms until an admin turns it on

    assert (await client.post("/api/sources/careerlift/run")).status_code == 202
    assert enqueued[-1] == ("harvest_source", ("careerlift",))

    # Adding a board checks that it exists first.
    def fake_fetcher(**kwargs: object):  # type: ignore[no-untyped-def]
        def route(request: httpx.Request) -> httpx.Response:
            if "/boards/nope/" in str(request.url):
                return httpx.Response(404)
            return httpx.Response(200, json={"jobs": [{"company_name": "Acme Inc"}]})

        return make_fetcher(route)

    monkeypatch.setattr(app.api.sources, "HttpFetcher", fake_fetcher)
    resp = await client.post("/api/boards", json={"provider": "greenhouse", "token": "nope"})
    assert resp.status_code == 422
    resp = await client.post("/api/boards", json={"provider": "greenhouse", "token": "acme"})
    assert resp.status_code == 201 and resp.json()["company"] == "Acme Inc"
    board_id = resp.json()["id"]
    assert (
        await client.post("/api/boards", json={"provider": "greenhouse", "token": "acme"})
    ).status_code == 409
    resp = await client.post("/api/boards", json={"provider": "greenhouse", "token": "../etc"})
    assert resp.status_code == 422

    # A second account is not an admin.
    await client.post("/api/auth/logout")
    await signup_verified(client, outbox, "student@example.com")
    assert (await client.get("/api/auth/me")).json()["is_admin"] is False
    assert (await client.post("/api/sources/careerlift/run")).status_code == 403
    assert (await client.delete(f"/api/boards/{board_id}")).status_code == 403
    assert (await client.patch("/api/sources/lever", json={"enabled": False})).status_code == 403
    assert len((await client.get("/api/boards")).json()) == 1  # but can see them


async def test_search_reads_descriptions_through_the_index(user_client: AsyncClient) -> None:
    """Descriptions are searched by word (via `ix_jobs_description_search`), with the cases a
    plain word search would miss still found."""
    jobs = {
        "1": ("Frontend Intern", "Our stack is TypeScript/Node/React, deployed on AWS."),
        "2": ("Data Intern", "You will write PostgreSQL and MySQL queries every day."),
        "3": ("Systems Intern", "Performance work in modern C++ and Rust."),
        "4": ("Design Intern", "Wireframes in Figma for our developer tools."),
        "5": ("Backend Intern", "Services in C# on ASP.NET Core."),
    }
    async with SessionLocal() as s:
        s.add_all(make_job(external_id=k, url=f"https://example.com/j/{k}", role=role,
                           description=text, canonical_key=k) for k, (role, text) in jobs.items())  # fmt: skip
        await s.commit()

    async def roles(q: str) -> set[str]:
        page = (await user_client.get("/api/jobs", params={"q": q})).json()
        return {j["role"] for j in page["items"]}

    assert await roles("react") == {"Frontend Intern"}  # inside "TypeScript/Node/React"
    assert await roles("node") == {"Frontend Intern"}
    assert await roles("sql") == {"Data Intern"}  # "PostgreSQL", "MySQL"
    assert await roles("c++") == {"Systems Intern"}  # spelled "cplusplus" in the index
    assert await roles("c#") == {"Backend Intern"}
    assert await roles(".net") == {"Backend Intern"}  # inside "ASP.NET"
    assert await roles("asp.net") == {"Backend Intern"}
    assert await roles("develop") == {"Design Intern"}  # word starts: "developer"
    assert await roles("figma react") == set()  # every word must match
    assert await roles("data") == {"Data Intern"}  # titles still match anywhere


async def test_city_experience_and_best_match(user_client: AsyncClient) -> None:
    """The City filter knows a city's other names; "Experience asked" keeps jobs that don't say;
    searching puts jobs with the words in the title first."""
    async with SessionLocal() as s:
        s.add_all([
            make_job(external_id="a", url="https://example.com/j/a", canonical_key="a",
                     role="Software Engineer", location="Bangalore, India", min_years=1,
                     description="We use React every day."),
            make_job(external_id="b", url="https://example.com/j/b", canonical_key="b",
                     role="React Developer", location="Gurugram, Haryana", min_years=4,
                     description="Frontend work."),
            make_job(external_id="c", url="https://example.com/j/c", canonical_key="c",
                     role="Data Analyst", location="Pune", description="SQL and dashboards."),
        ])  # fmt: skip
        await s.commit()

    async def roles(**params: object) -> list[str]:
        page = (await user_client.get("/api/jobs", params=params)).json()
        return [j["role"] for j in page["items"]]

    assert await roles(location="bengaluru") == ["Software Engineer"]
    assert await roles(location="delhi-ncr") == ["React Developer"]
    assert await roles(q="react bangalore") == ["Software Engineer"]  # a city typed in search
    assert set(await roles(max_years=2)) == {"Software Engineer", "Data Analyst"}  # unstated kept
    assert (await roles(q="react"))[0] == "React Developer"  # title hit first
    public = (await user_client.get("/api/public/jobs", params={"location": "pune"})).json()
    assert [j["role"] for j in public["items"]] == ["Data Analyst"]
