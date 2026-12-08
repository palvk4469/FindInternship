"""Visitors can browse open jobs before signing up; nothing personal is shown."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.config import get_settings
from app.db import SessionLocal
from tests.matching_helpers import make_job


async def seed() -> None:
    async with SessionLocal() as s:
        s.add(make_job(external_id="1", url="https://example.com/1", first_seen=datetime.now(UTC)))
        s.add(make_job(external_id="2", url="https://example.com/2", company="Remote Co",
                       role="Frontend Intern", workplace="remote",
                       first_seen=datetime.now(UTC) - timedelta(days=3)))  # fmt: skip
        s.add(make_job(external_id="3", url="https://example.com/3", status="closed"))
        s.add(make_job(external_id="4", url="https://example.com/4", company="Old Co",
                       job_type="full_time", role="Engineer",
                first_seen=datetime.now(UTC) - timedelta(days=9)))  # fmt: skip
        await s.commit()


async def test_public_jobs_without_login(client: AsyncClient) -> None:
    await seed()
    resp = await client.get("/api/public/jobs")
    assert resp.status_code == 200 and "max-age" in resp.headers["cache-control"]
    page = resp.json()
    assert page["total"] == 3 and page["page_size"] == 20  # closed jobs are left out
    assert page["items"][0]["company"] == "Acme Labs"  # newest first
    assert "description" not in page["items"][0]
    remote = (await client.get("/api/public/jobs", params={"workplace": "remote"})).json()
    assert [j["company"] for j in remote["items"]] == ["Remote Co"]
    interns = (
        await client.get("/api/public/jobs", params={"job_type": "internship", "q": "frontend"})
    ).json()
    assert interns["total"] == 1
    oldest = (await client.get("/api/public/jobs", params={"sort": "oldest"})).json()
    assert [j["company"] for j in oldest["items"]] == ["Old Co", "Remote Co", "Acme Labs"]
    fresh_3d = (await client.get("/api/public/jobs", params={"max_age_days": 4})).json()
    assert [j["company"] for j in fresh_3d["items"]] == ["Acme Labs", "Remote Co"]
    assert (await client.get("/api/public/jobs", params={"page": 26})).status_code == 422


async def test_public_stats(client: AsyncClient) -> None:
    await seed()
    async with SessionLocal() as s:  # a new fresher job counts as new; a senior one would not
        s.add(make_job(external_id="5", url="https://example.com/5", company="Acme Labs",
                       job_type="full_time", level="entry", first_seen=datetime.now(UTC)))  # fmt: skip
        await s.commit()
    stats = (await client.get("/api/public/stats")).json()
    assert stats == {"open_jobs": 4, "internships": 2, "fresher_jobs": 1, "companies": 3,
                     "new_today": 2, "sources": 1, "experienced_jobs": 1}  # fmt: skip


async def test_operator_can_turn_it_off(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "public_jobs", False)
    assert (await client.get("/api/public/jobs")).status_code == 404
    assert (await client.get("/api/public/stats")).status_code == 404
