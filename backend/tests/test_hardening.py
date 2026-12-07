from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update

from app.config import get_settings
from app.db import SessionLocal
from app.models import Application, EmailLog, Job, User
from app.services.mail import MemoryTransport
from app.services.retention import purge
from tests.conftest import PASSWORD, signup_verified
from tests.matching_helpers import make_job


async def test_signup_rate_limit(client: AsyncClient) -> None:
    for _ in range(3):
        resp = await client.post(
            "/api/auth/signup", json={"email": "a@example.com", "password": PASSWORD}
        )
        assert resp.status_code == 202
    resp = await client.post(
        "/api/auth/signup", json={"email": "a@example.com", "password": PASSWORD}
    )
    assert resp.status_code == 429 and int(resp.headers["retry-after"]) > 0
    assert "Too many attempts" in resp.json()["detail"]


async def test_security_headers_and_request_id(client: AsyncClient) -> None:
    resp = await client.get("/api/health", headers={"X-Request-ID": "abc123"})
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert resp.headers["cache-control"] == "no-store"
    assert resp.headers["x-request-id"] == "abc123"


async def test_oversized_requests_rejected(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/auth/login", content=b"x", headers={"content-length": str(50 * 1024 * 1024),
                                                  "content-type": "application/json"},
    )  # fmt: skip
    assert resp.status_code == 413


async def test_readiness(client: AsyncClient) -> None:
    resp = await client.get("/api/health/ready")
    assert resp.status_code == 200 and resp.json()["database"] == "ok"


async def test_closed_and_restricted_signups(
    client: AsyncClient, outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "allowed_email_domains", ["example.edu"])
    resp = await client.post(
        "/api/auth/signup", json={"email": "x@gmail.com", "password": PASSWORD}
    )
    assert resp.status_code == 403 and "@example.edu" in resp.json()["detail"]
    monkeypatch.setattr(settings, "allowed_email_domains", [])
    monkeypatch.setattr(settings, "signups_open", False)
    await signup_verified(
        client, outbox, "first@example.com"
    )  # the very first account always works
    resp = await client.post(
        "/api/auth/signup", json={"email": "second@example.com", "password": PASSWORD}
    )
    assert resp.status_code == 403


async def test_max_users_counts_verified_accounts(
    client: AsyncClient, outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "max_users", 1)
    pending = await client.post(
        "/api/auth/signup", json={"email": "pending@example.com", "password": PASSWORD}
    )
    assert pending.status_code == 202  # unverified sign-ups don't use up the only place
    await signup_verified(client, outbox, "first@example.com")
    for email in ("second@example.com", "first@example.com"):
        resp = await client.post("/api/auth/signup", json={"email": email, "password": PASSWORD})
        assert resp.status_code == 403 and "full" in resp.json()["detail"]


async def test_meta_shows_who_runs_this_copy(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert (await client.get("/api/meta")).json() == {"operator_contact": ""}
    monkeypatch.setattr(get_settings(), "operator_contact", "admin@example.com")
    assert (await client.get("/api/meta")).json() == {"operator_contact": "admin@example.com"}


async def test_admin_system_status(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox, "admin@example.com")
    data = (await client.get("/api/admin/system")).json()
    assert data["services"]["database"] == "ok" and data["users"] == 1
    await client.post("/api/auth/logout")
    await signup_verified(client, outbox, "student@example.com")
    assert (await client.get("/api/admin/system")).status_code == 403


async def test_retention(user_client: AsyncClient) -> None:
    old = datetime.now(UTC) - timedelta(days=200)
    me = (await user_client.get("/api/auth/me")).json()
    async with SessionLocal() as s:
        stale = make_job(external_id="old", canonical_key="old", status="closed", last_seen=old)
        applied = make_job(external_id="kept", canonical_key="kept", status="closed", last_seen=old)
        s.add_all([stale, applied, make_job(external_id="open", canonical_key="open")])
        await s.flush()
        s.add(Application(user_id=me["id"], job_id=applied.id, company_norm="acme", source="x",
                          channel="handoff", status="submitted"))  # fmt: skip
        s.add(EmailLog(kind="otp_verify", to_address="x@example.com", subject="x", status="sent",
                       created_at=old))  # fmt: skip
        await s.commit()
        result = await purge(s)
        assert result["jobs"] == 1 and result["email_log"] == 1
        assert await s.scalar(select(func.count()).select_from(Job)) == 2  # applied-to job kept


async def test_last_seen_is_recorded_once_in_a_while(user_client: AsyncClient) -> None:
    async def seen() -> datetime | None:
        async with SessionLocal() as s:
            return (await s.scalar(select(User))).last_seen_at  # type: ignore[union-attr]

    await user_client.get("/api/auth/me")
    first = await seen()
    assert first is not None
    await user_client.get("/api/auth/me")
    assert await seen() == first  # not touched again within 12 hours
    async with SessionLocal() as s:
        await s.execute(update(User).values(last_seen_at=first - timedelta(hours=13)))
        await s.commit()
    await user_client.get("/api/auth/me")
    later = await seen()
    assert later is not None and later > first - timedelta(hours=1)


async def test_admin_sees_usage_numbers(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox, "admin@example.com")
    metrics = (await client.get("/api/admin/system")).json()["metrics"]
    assert metrics["verified_users"] == 1 and metrics["active_last_7_days"] == 1
    assert metrics["applications_submitted"] == 0
    assert metrics["median_hours_to_first_application"] is None
    assert metrics["match_feedback"] == {"useful": 0, "not_useful": 0}
