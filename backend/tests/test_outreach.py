"""Outreach emails: drafted from confirmed facts, checked, and sent only when the student says."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from pydantic import BaseModel
from sqlalchemy import select, update

import app.services.outreach as outreach_service
from app.db import SessionLocal
from app.models import CompanyContact, CompanySignal, Outreach, Preferences, User
from app.services import contacts
from app.services.mail import MemoryTransport
from app.services.outreach import dispatch_due
from app.services.outreach.draft import DraftOutput, template, write
from app.services.outreach.quality import check
from tests.matching_helpers import FACTS, make_job
from tests.test_applications import sent_to, setup

NOW = datetime.now(UTC)


def signal(**kw: Any) -> CompanySignal:
    defaults: dict[str, Any] = {
        "company": "Acme Labs", "company_norm": "acme", "kind": "funding",
        "title": "Fintech Startup Acme Labs Raises $20 Mn In Series B", "source": "inc42",
        "url": "https://news.example/acme", "amount": "$20 Mn", "published_at": NOW, "details": {},
    }  # fmt: skip
    defaults.update(kw)
    return CompanySignal(**defaults)


class FakeLLM:
    name = "fake"
    model = "fake-1"

    def __init__(self, paragraphs: list[str], fact_ids: list[str] | None = None) -> None:
        self.paragraphs = paragraphs
        self.fact_ids = fact_ids or []
        self.prompts: list[str] = []

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        self.prompts.append(prompt)
        assert schema is DraftOutput
        return schema.model_validate({"subject": "Backend intern who built Campus Connect",
                                      "paragraphs": self.paragraphs, "fact_ids": self.fact_ids})  # fmt: skip


def test_quality_flags_what_founders_skip() -> None:
    bad = check("Application for internship",
                "Respected Sir/Ma'am, I hope this email finds you well. I am writing to express my "
                "interest in your esteemed organization. Kindly consider me.", "Acme Labs")  # fmt: skip
    assert bad.score < 40 and any("stock phrases" in n for n in bad.notes)
    good = check(
        "Backend intern for Acme Labs",
        "Congrats on Acme Labs' Series B. I'm a B.Tech CS student who built REST APIs with FastAPI "
        "serving 2k daily users during my internship, and a real-time chat app for 500+ students. "
        "Your team is hiring backend engineers and I'd love to help while I learn. Would you be "
        "open to a 15-minute call about interning with you this summer? My resume is attached, "
        "and my GitHub has the code for both projects if you'd like a look first.",
        "Acme Labs",
    )
    assert good.score >= 85, good.notes


def test_template_uses_only_facts_and_the_headline() -> None:
    d = template(FACTS, "Acme Labs", None, signal())
    assert "Congratulations on Acme Labs's $20 Mn raise" in d.body
    assert "Campus Connect" in d.body or "Acme Labs, I built" in d.body
    assert "15-minute call" in d.body and d.subject.startswith("Internship at Acme Labs")
    kinds = {e["kind"] for e in d.evidence}
    assert kinds == {"signal", "fact"}


async def test_ai_draft_is_guarded() -> None:
    llm = FakeLLM(
        [
            "Congrats on Acme Labs' Series B. I also saw your Series C valuation news.",
            "I built REST APIs with FastAPI and PostgreSQL serving 2k daily users. "
            "I have 3 years of Kubernetes experience.",
            "Would you be open to a 15-minute call? My resume is attached.",
        ],
        fact_ids=["b_1", "nope"],
    )
    d = await write(FACTS, "Acme Labs", None, signal(), llm, voice_sample="hey! short and direct")  # type: ignore[arg-type]
    assert d.method == "llm:fake"
    assert "Kubernetes" not in d.body  # invented skill
    assert "valuation" not in d.body  # not in the headline
    assert "Series B" in d.body and "2k daily users" in d.body
    assert {"kind": "fact", "id": "b_1", "label": "Backend Intern at Acme Labs"} in d.evidence
    assert "<sample>" in llm.prompts[0]

    mostly_made_up = FakeLLM(["I led a team of 40 at Google.", "I have 9 Kaggle golds.", "Hi."])
    fallback = await write(FACTS, "Acme Labs", None, signal(), mostly_made_up)  # type: ignore[arg-type]
    assert fallback.method == "template" and "Google" not in fallback.body


async def seed() -> None:
    async with SessionLocal() as s:
        s.add(signal())
        s.add(make_job(external_id="1", url="https://example.com/1", company="Acme Labs",
                       apply_url="mailto:careers@acme.example", apply_kind="email",
                       first_seen=NOW))  # fmt: skip
        await s.commit()
        await contacts.collect(s, NOW)


async def test_outreach_end_to_end(user_client: AsyncClient, outbox: MemoryTransport) -> None:
    await setup(user_client)
    await seed()
    async with SessionLocal() as s:
        contact = await s.scalar(select(CompanyContact))
        assert contact is not None
    resp = await user_client.post("/api/outreach", json={"contact_id": str(contact.id)})
    assert resp.status_code == 201, resp.text
    o = resp.json()
    assert o["company"] == "Acme Labs" and o["to_address"] == "careers@acme.example"
    assert o["signal"]["amount"] == "$20 Mn" and o["status"] == "draft"
    assert o["body"].startswith("Hi Acme Labs team,") and "Asha Verma" in o["body"]
    assert o["quality"] >= 40 and o["method"] == "template"

    again = await user_client.post("/api/outreach", json={"company": "Acme Labs Pvt Ltd"})
    assert again.status_code == 409 and o["id"] in again.text

    cliche = "Respected Sir/Ma'am, kindly consider me for your esteemed organization."
    edited = (await user_client.patch(f"/api/outreach/{o['id']}", json={"body": cliche})).json()
    assert edited["quality"] < 40 and edited["quality_notes"]
    blocked = await user_client.post(f"/api/outreach/{o['id']}/send", json={})
    assert blocked.status_code == 400 and blocked.json()["detail"]["code"] == "quality"

    await user_client.post(f"/api/outreach/{o['id']}/regenerate")
    queued = await user_client.post(f"/api/outreach/{o['id']}/send", json={})
    assert queued.status_code == 200 and queued.json()["status"] == "queued"
    assert (
        await user_client.patch(f"/api/outreach/{o['id']}", json={"body": "x"})
    ).status_code == 409

    async with SessionLocal() as s:
        assert await dispatch_due(s, NOW + timedelta(hours=1)) == {"sent": 1}
    [mail] = sent_to(outbox, "careers@acme.example")
    assert mail["Reply-To"] == "asha@gmail.com" and "Acme Labs" in mail["Subject"]
    done = (await user_client.get(f"/api/outreach/{o['id']}")).json()
    assert done["status"] == "sent" and done["sent_at"]
    async with SessionLocal() as s:
        row = await s.get(Outreach, o["id"])
        assert row is not None and row.message_id.startswith("<")

    assert (await user_client.post(f"/api/outreach/{o['id']}/close")).json()["status"] == "closed"
    reopened = await user_client.post("/api/outreach", json={"company": "Acme Labs"})
    assert reopened.status_code == 201  # closed ones don't block a new email
    assert reopened.json()["to_address"] == "careers@acme.example"  # the published contact


async def test_daily_limits_and_opt_outs(user_client: AsyncClient, outbox: MemoryTransport) -> None:
    user = await setup(user_client)
    await seed()
    first = (await user_client.post("/api/outreach", json={"company": "Acme Labs",
                                                           "to_address": "a@acme.example"})).json()  # fmt: skip
    await user_client.post(f"/api/outreach/{first['id']}/send", json={"override_quality": True})
    async with SessionLocal() as s:
        await dispatch_due(s, NOW + timedelta(hours=1))
        await s.execute(update(Preferences).where(Preferences.user_id == user.id).values(
            data=Preferences.data.op("||")({"daily_cap": 1, "per_source_daily_cap": 1})))  # fmt: skip
        await s.commit()
    second = (await user_client.post("/api/outreach", json={"company": "Pixel Co",
                                                            "to_address": "b@pixel.example"})).json()  # fmt: skip
    capped = await user_client.post(f"/api/outreach/{second['id']}/send",
                                    json={"override_quality": True})  # fmt: skip
    assert capped.status_code == 400 and capped.json()["detail"]["code"] == "daily_cap"

    async with SessionLocal() as s:
        await contacts.opt_out(s, "b@pixel.example")
    opted = await user_client.post(f"/api/outreach/{second['id']}/send",
                                   json={"override_quality": True})  # fmt: skip
    assert opted.json()["detail"]["code"] == "opted_out"


async def test_needs_confirmed_facts(client: AsyncClient, outbox: MemoryTransport) -> None:
    from tests.conftest import signup_verified

    await signup_verified(client, outbox, "new@example.com")
    resp = await client.post("/api/outreach", json={"company": "Acme Labs"})
    assert resp.status_code == 400 and "Confirm your profile facts" in resp.json()["detail"]


async def test_voice_sample_feeds_the_ai(
    user_client: AsyncClient, outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    await setup(user_client)
    await user_client.put("/api/outreach/voice", json={"sample": "Hey! Quick one from me."})
    assert (await user_client.get("/api/outreach/voice")).json()["sample"].startswith("Hey!")
    llm = FakeLLM(["Hi from Acme Labs fan. Would you be open to a quick call? Resume attached."])
    monkeypatch.setattr(outreach_service, "get_llm", lambda settings: llm)
    resp = await user_client.post("/api/outreach", json={"company": "Acme Labs",
                                                         "to_address": "x@acme.example"})  # fmt: skip
    assert resp.json()["method"] == "llm:fake" and "Quick one from me" in llm.prompts[0]
    async with SessionLocal() as s:
        assert await s.scalar(select(User)) is not None
