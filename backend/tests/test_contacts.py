"""Hiring contacts: only addresses companies published, private ones stay private, opt-out."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.db import SessionLocal
from app.models import CompanyContact, CompanySignal
from app.services import contacts
from app.services.contacts import emails_in, kind_of
from app.services.mail import MemoryTransport
from tests.conftest import signup_verified
from tests.matching_helpers import make_job

NOW = datetime.now(UTC)


def test_emails_in_text() -> None:
    text = (
        "Apply: careers@acme.in or write to Priya (priya.s@acme.in). jobs [at] pixel [dot] co. "
        "Questions: support@acme.in, noreply@acme.in, you@example.com"
    )
    assert emails_in(text) == ["careers@acme.in", "priya.s@acme.in", "jobs@pixel.co"]
    assert kind_of("careers@acme.in") == "role" and kind_of("priya.s@acme.in") == "person"
    assert kind_of("talent-india@acme.in") == "role"


async def seed() -> None:
    async with SessionLocal() as s:
        s.add(make_job(external_id="1", url="https://example.com/1", company="Acme Labs",
                       apply_url="mailto:careers@acme.in?subject=Intern", apply_kind="email",
                       description="Build APIs. Questions? priya@acme.in"))  # fmt: skip
        s.add(make_job(external_id="2", url="https://example.com/2", company="Closed Co",
                       status="closed", description="hr@closed.example"))  # fmt: skip
        s.add(CompanySignal(company="Robotics Co", company_norm="robotics", kind="hiring",
                            title="Robotics Co | Intern", source="hn",
                            url="https://news.ycombinator.com/item?id=1", published_at=NOW,
                            details={"text": "Email founders at robotics.dev or jobs@robotics.dev"}))  # fmt: skip
        await s.commit()


async def test_collect_only_published_addresses() -> None:
    await seed()
    async with SessionLocal() as s:
        assert await contacts.collect(s, NOW) == 3
    async with SessionLocal() as s:
        rows = {r.email: r for r in await s.scalars(select(CompanyContact))}
    assert set(rows) == {"careers@acme.in", "priya@acme.in", "jobs@robotics.dev"}
    assert rows["careers@acme.in"].source == "job" and rows["careers@acme.in"].kind == "role"
    assert rows["jobs@robotics.dev"].source_url.startswith("https://news.ycombinator.com/")
    async with SessionLocal() as s:
        assert await contacts.collect(s, NOW + timedelta(hours=2)) == 0  # seen again, not added


async def test_old_contacts_expire() -> None:
    await seed()
    async with SessionLocal() as s:
        await contacts.collect(s, NOW)
    async with SessionLocal() as s:
        await s.execute(CompanyContact.__table__.delete().where(CompanyContact.source == "job"))
        await s.commit()
    async with SessionLocal() as s:
        # A year later the HN post is long gone, so its address is no longer seen and expires.
        await contacts.collect(s, NOW + timedelta(days=400))
        assert not list(await s.scalars(select(CompanyContact.email).where(
            CompanyContact.source == "hn")))  # fmt: skip


async def test_company_contacts_and_private_ones(
    client: AsyncClient, outbox: MemoryTransport
) -> None:
    await seed()
    async with SessionLocal() as s:
        await contacts.collect(s, NOW)
    await signup_verified(client, outbox, "a@example.com")
    mine = await client.post("/api/contacts", json={"company": "Acme Labs",
                                                    "email": "CTO@acme.in", "name": "Ravi"})  # fmt: skip
    assert mine.status_code == 201 and mine.json()["email"] == "cto@acme.in"
    out = (await client.get("/api/companies/acme/contacts", params={"company": "Acme Labs"})).json()
    emails = [c["email"] for c in out["contacts"]]
    assert emails[0] == "cto@acme.in" and set(emails) == {"cto@acme.in", "careers@acme.in",
                                                          "priya@acme.in"}  # fmt: skip
    assert "linkedin.com/search/results/people" in out["linkedin_search"]
    assert "Acme+Labs" in out["linkedin_search"]
    await client.post("/api/auth/logout")

    await signup_verified(client, outbox, "b@example.com")
    out_b = (await client.get("/api/companies/acme/contacts")).json()
    assert "cto@acme.in" not in [c["email"] for c in out_b["contacts"]]  # A's stays A's
    assert (await client.delete(f"/api/contacts/{mine.json()['id']}")).status_code == 404


async def test_hiring_now_counts_contacts(client: AsyncClient, outbox: MemoryTransport) -> None:
    await seed()
    async with SessionLocal() as s:
        await contacts.collect(s, NOW)
    await signup_verified(client, outbox, "a@example.com")
    rows = (await client.get("/api/signals")).json()
    assert rows[0]["company"] == "Robotics Co" and rows[0]["contacts"] == 1


async def test_opt_out_needs_the_inbox(
    client: AsyncClient, outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    await seed()
    async with SessionLocal() as s:
        await contacts.collect(s, NOW)
    resp = await client.post("/api/public/contacts/optout", json={"email": "Priya@acme.in"})
    assert resp.status_code == 200
    mail = outbox.outbox[-1]
    assert mail["To"] == "priya@acme.in"
    body = mail.get_body(("plain",)).get_content()  # type: ignore[union-attr]
    token = body.split("token=")[1].split()[0]
    bad = await client.post("/api/public/contacts/optout/confirm", json={"token": "x" * 20})
    assert bad.status_code == 400
    ok = await client.post("/api/public/contacts/optout/confirm", json={"token": token})
    assert ok.status_code == 200
    async with SessionLocal() as s:
        assert await contacts.collect(s, NOW + timedelta(hours=2)) == 0  # never re-added
        emails = set(await s.scalars(select(CompanyContact.email)))
    assert "priya@acme.in" not in emails and "careers@acme.in" in emails

    await signup_verified(client, outbox, "a@example.com")
    again = await client.post("/api/contacts", json={"company": "Acme", "email": "priya@acme.in"})
    assert again.status_code == 422  # a student can't add it back either
