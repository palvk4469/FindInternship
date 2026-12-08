"""The receipt's resume download, and the admin's daily WhatsApp post."""

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import update

from app.db import SessionLocal
from app.models import Job
from app.services.channel_post import render
from app.services.mail import MemoryTransport
from tests.conftest import signup_verified
from tests.matching_helpers import make_job
from tests.test_applications import add_jobs, match_ids, setup

NOW = datetime.now(UTC)


async def test_receipt_serves_the_resume_that_was_sent(
    client: AsyncClient, outbox: MemoryTransport
) -> None:
    await signup_verified(client, outbox, "asha@example.com")
    user = await setup(client)
    await add_jobs(make_job(role="Backend Developer Intern", apply_kind="external",
                            apply_url="https://acme.example/careers/1"))  # fmt: skip
    mid = (await match_ids(user))["Backend Developer Intern"]
    app_id = (await client.post("/api/applications", json={"match_id": mid})).json()["id"]
    marked = await client.post(f"/api/applications/{app_id}/mark", json={"action": "applied"})
    assert marked.json()["status"] == "submitted" and marked.json()["has_resume"] is True
    pdf = await client.get(f"/api/applications/{app_id}/resume")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert pdf.headers["content-type"] == "application/pdf"

    await client.post("/api/auth/logout")
    await signup_verified(client, outbox, "other@example.com")
    assert (await client.get(f"/api/applications/{app_id}/resume")).status_code == 404


async def test_whatsapp_post_for_admins(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox, "admin@example.com")  # first account: admin
    old = NOW - timedelta(days=5)
    await add_jobs(
        make_job(external_id="1", company="Acme Labs", role="Backend Intern", stipend_min=20000,
                 stipend_max=25000, url="https://acme.example/1"),
        make_job(external_id="2", company="Acme Labs", role="Frontend Intern", stipend_min=30000,
                 stipend_max=30000, url="https://acme.example/2"),  # same company: one only
        make_job(external_id="3", company="Pixel Works", role="Data Intern", stipend_min=None,
                 stipend_max=None, workplace="remote", location="Remote",
                 url="https://pixel.example/3"),
        make_job(external_id="4", company="Shady Co", role="Sales Intern", flags=["mlm"],
                 url="https://shady.example/4"),
        make_job(external_id="5", company="Old Co", role="ML Intern", url="https://old.example/5"),
        make_job(external_id="6", company="Stripe", role="Software Intern", source="greenhouse",
                 location="San Francisco, CA", url="https://stripe.example/6"),
        make_job(external_id="7", company="Unpaid Co", role="Design Intern", stipend_min=0,
                 stipend_max=0, url="https://unpaid.example/7"),
        make_job(external_id="8", company="Big Co", role="Full Stack Developer", job_type="full_time",
                 url="https://big.example/8"),
    )  # fmt: skip
    async with SessionLocal() as s:
        await s.execute(update(Job).where(Job.company == "Old Co").values(posted_at=old))
        await s.commit()
    post = (await client.get("/api/admin/channel-post")).json()
    assert post["count"] == 2
    text = post["text"]
    assert text.startswith("*Fresh paid internships · ")
    # Known stipends first; one role per company; flagged, old, abroad and unpaid left out.
    assert text.index("Acme Labs") < text.index("Pixel Works")
    assert "*Frontend Intern* · Acme Labs" in text and "Backend Intern" not in text
    for gone in ("Shady Co", "Old Co", "Stripe", "Unpaid Co", "Big Co"):
        assert gone not in text
    assert "https://acme.example/2" in text and "Remote" in text
    assert text.rstrip().endswith("http://localhost:3000")

    await client.post("/api/auth/logout")
    await signup_verified(client, outbox, "student@example.com")
    assert (await client.get("/api/admin/channel-post")).status_code == 403


def test_post_format() -> None:
    job = make_job(company="Acme Labs", role="Backend Intern", stipend_text="₹20,000 /month",
                   url="https://acme.example/1")  # fmt: skip
    text = render([job], "https://findintern.tech", datetime(2026, 12, 8, tzinfo=UTC))
    assert text.splitlines()[:5] == [
        "*Fresh paid internships · 8 Dec*",
        "",
        "1. *Backend Intern* · Acme Labs",
        "   Bengaluru · ₹20,000 /month",
        "   https://acme.example/1",
    ]
    assert "Free, no card: https://findintern.tech" in text


def test_post_keeps_long_listings_short() -> None:
    many = make_job(company="Coco", role="Developer", location="Guntur, Tenali, Vijayawada, Amaravati",
                    stipend_min=2500, stipend_max=55000, stipend_text="₹ 2,500 - 55,000 /month")  # fmt: skip
    text = render([many], "https://findintern.tech")
    assert "Guntur, Tenali +2 more · ₹ 2,500 - 55,000 /month" in text
