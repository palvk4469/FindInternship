import httpx
import pytest
from httpx import AsyncClient

import app.api.sources
from app.db import SessionLocal
from app.services.harvest import run_source
from app.services.mail import MemoryTransport
from tests.conftest import signup_verified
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
    }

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
