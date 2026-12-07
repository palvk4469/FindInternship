"""Admin Insights: students, the funnel, outcomes students report, jobs and failures; and admins."""

import pytest
from httpx import AsyncClient

from app.config import get_settings
from app.services.mail import MemoryTransport
from tests.conftest import PASSWORD, signup_verified
from tests.matching_helpers import make_job
from tests.test_applications import add_jobs, match_ids, setup


async def _applied(client: AsyncClient) -> str:
    """One handoff application, marked as applied by the student."""
    user = await setup(client)
    await add_jobs(make_job(role="Backend Developer Intern", apply_kind="external",
                            apply_url="https://acme.example/careers/1"))  # fmt: skip
    mid = (await match_ids(user))["Backend Developer Intern"]
    app = (await client.post("/api/applications", json={"match_id": mid})).json()
    resp = await client.post(f"/api/applications/{app['id']}/mark", json={"action": "applied"})
    assert resp.json()["status"] == "submitted"
    return str(app["id"])


async def test_students_report_what_came_of_an_application(user_client: AsyncClient) -> None:
    app_id = await _applied(user_client)
    resp = await user_client.put(f"/api/applications/{app_id}/result", json={"result": "offer"})
    assert resp.status_code == 200
    assert resp.json()["result"] == "offer" and resp.json()["result_at"]
    detail = (await user_client.get(f"/api/applications/{app_id}")).json()
    assert detail["events"][-1]["note"] == "Result: offer."
    cleared = await user_client.put(f"/api/applications/{app_id}/result", json={"result": ""})
    assert cleared.json()["result"] == "" and cleared.json()["result_at"] is None
    bad = await user_client.put(f"/api/applications/{app_id}/result", json={"result": "hired"})
    assert bad.status_code == 422


async def test_result_needs_the_application_to_be_sent(user_client: AsyncClient) -> None:
    user = await setup(user_client)
    await add_jobs(make_job(role="Backend Developer Intern", apply_kind="external",
                            apply_url="https://acme.example/careers/1"))  # fmt: skip
    mid = (await match_ids(user))["Backend Developer Intern"]
    app = (await user_client.post("/api/applications", json={"match_id": mid})).json()
    resp = await user_client.put(
        f"/api/applications/{app['id']}/result", json={"result": "interview"}
    )
    assert resp.status_code == 409


async def test_insights_for_admins_only(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox, "admin@example.com")  # first account: admin
    app_id = await _applied(client)
    await client.put(f"/api/applications/{app_id}/result", json={"result": "interview"})

    data = (await client.get("/api/admin/insights")).json()
    assert data["students"]["total"] == 1 and data["students"]["verified"] == 1
    assert data["students"]["active_today"] == 1 and len(data["students"]["signups_by_day"]) == 30
    funnel = {s["step"]: s["students"] for s in data["funnel"]}
    assert funnel["Confirmed profile facts"] == 1 and funnel["Applied"] == 1
    assert funnel["Got an interview"] == 1 and funnel["Got an offer"] == 0
    assert data["outcomes"]["interviews"] == 1 and data["help"]["applications_sent"] == 1
    assert data["jobs"]["open"] == 1
    paused = {s["name"]: s["enabled"] for s in data["jobs"]["sources"]}
    assert paused["careerlift"] is False and paused["greenhouse"] is True
    assert data["recent_signups"][0]["email"] == "admin@example.com"
    assert data["recent_signups"][0]["applications"] == 1
    assert data["admins"]["current"] == ["admin@example.com"]

    await client.post("/api/auth/logout")
    await signup_verified(client, outbox, "student@example.com")
    assert (await client.get("/api/admin/insights")).status_code == 403


async def test_admin_email_takes_several_addresses(
    client: AsyncClient, outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ADMIN_EMAIL", "owner@example.com, Mailer@Example.com")
    get_settings.cache_clear()
    try:
        for email, admin in (("owner@example.com", True), ("mailer@example.com", True),
                             ("student@example.com", False)):  # fmt: skip
            await signup_verified(client, outbox, email)
            assert (await client.get("/api/auth/me")).json()["is_admin"] is admin, email
            await client.post("/api/auth/logout")

        # Updating ADMIN_EMAIL syncs existing accounts on their next login.
        monkeypatch.setenv("ADMIN_EMAIL", "owner@example.com, student@example.com")
        get_settings.cache_clear()
        await client.post(
            "/api/auth/login", json={"email": "student@example.com", "password": PASSWORD}
        )
        assert (await client.get("/api/auth/me")).json()["is_admin"] is True
        await client.post("/api/auth/logout")
        await client.post(
            "/api/auth/login", json={"email": "mailer@example.com", "password": PASSWORD}
        )
        assert (await client.get("/api/auth/me")).json()["is_admin"] is False
    finally:
        get_settings.cache_clear()
