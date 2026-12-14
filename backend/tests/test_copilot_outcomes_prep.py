"""Tests for Telegram co-pilot picks/buttons, outcomes analytics, and interview prep packs."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import update

from app.db import SessionLocal
from app.models import (
    Application,
    CodingProfile,
    CompanyContact,
    CompanySignal,
    Match,
    Outreach,
    Preferences,
    UserSettings,
)
from app.services import copilot, outcomes, prep, telegram
from app.services.mail import MemoryTransport
from tests.conftest import signup_verified
from tests.matching_helpers import FACTS, make_job
from tests.test_applications import setup

NOW = datetime(2026, 12, 6, 4, 0, tzinfo=UTC)  # 09:30 IST


class FakeTelegram:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, Any]] = []

    async def send(self, chat_id: str, text: str, buttons: list[list[Any]] | None = None) -> bool:
        self.sent.append((chat_id, text, buttons))
        return True


def _fake_tg(monkeypatch: pytest.MonkeyPatch) -> FakeTelegram:
    fake = FakeTelegram()
    monkeypatch.setattr(telegram, "enabled", lambda: True)
    monkeypatch.setattr(telegram, "send_message", fake.send)
    return fake


def test_picks_due_for_schedule() -> None:
    s = UserSettings(
        user_id="00000000-0000-0000-0000-000000000001",
        timezone="Asia/Kolkata",
        telegram_chat_id="123",
        picks_enabled=True,
        picks_hour=9,
    )
    assert copilot.picks_due_for(s, NOW)  # 09:30 IST >= 9
    s.picks_hour = 10
    assert not copilot.picks_due_for(s, NOW)  # 09:30 IST < 10
    s.picks_hour = 9
    s.last_picks_at = NOW - timedelta(minutes=10)
    assert not copilot.picks_due_for(s, NOW)  # already picked today
    s.picks_enabled = False
    s.last_picks_at = None
    assert not copilot.picks_due_for(s, NOW)


async def test_copilot_picks_commands_and_buttons(
    client: AsyncClient, outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _fake_tg(monkeypatch)
    await signup_verified(client, outbox, "asha@example.com")
    user = await setup(client)

    async with SessionLocal() as s:
        await s.execute(
            update(UserSettings)
            .where(UserSettings.user_id == user.id)
            .values(
                telegram_chat_id="999", timezone="Asia/Kolkata", picks_enabled=True, picks_hour=9
            )
        )
        j1 = make_job(external_id="1", role="Backend Intern", company="Acme Labs", company_norm="acme",
                      apply_kind="email", apply_url="mailto:jobs@acme.in",
                      skills=["Python", "FastAPI"])  # fmt: skip
        j2 = make_job(external_id="2", role="Platform Intern", company="Beta Co", company_norm="beta",
                      apply_kind="external", apply_url="https://beta.example/jobs/2")  # fmt: skip
        j_low = make_job(external_id="3", role="Sales Intern", company="Gamma", company_norm="gamma",
                         apply_kind="external", apply_url="https://gamma.example/3")  # fmt: skip
        s.add_all([j1, j2, j_low])
        await s.flush()
        s.add(
            CompanyContact(
                company="Acme Labs",
                company_norm="acme",
                email="cto@acme.in",
                name="Priya",
                title="CTO",
                kind="person",
                source="hn",
                source_url="https://news.ycombinator.com/item?id=1",
                found_at=NOW,
                last_seen_at=NOW,
            )
        )
        m1 = Match(user_id=user.id, job_id=j1.id, score=88, keyword_score=80, method="llm",
                   reasons={"summary": "Strong FastAPI fit", "gaps": ["Docker"]},
                   profile_hash="h1")  # fmt: skip
        m2 = Match(user_id=user.id, job_id=j2.id, score=72, keyword_score=72, method="keyword",
                   reasons={}, profile_hash="h1")  # fmt: skip
        m_low = Match(user_id=user.id, job_id=j_low.id, score=40, keyword_score=40,
                      method="keyword", reasons={}, profile_hash="h1")  # fmt: skip
        s.add_all([m1, m2, m_low])
        await s.commit()

        sent_users = await copilot.picks_due(s, NOW)
        assert sent_users == 1
        # Header + 2 qualifying matches (>= 60)
        assert len(fake.sent) == 3
        assert "88/100" in fake.sent[1][1]
        assert fake.sent[1][2] is not None

        # Running again the same day skips user because last_picks_at & picked_at are set
        fake.sent.clear()
        assert await copilot.picks_due(s, NOW) == 0

        # Commands: /pause, /status, /resume, /picks (unlinked chat fails safely)
        await copilot.command(s, "stranger", "/status", NOW)
        assert "isn't connected" in fake.sent[-1][1]

        await copilot.command(s, "999", "/pause", NOW)
        prefs_row = await s.get(Preferences, user.id)
        assert prefs_row and prefs_row.data.get("paused") is True

        await copilot.command(s, "999", "/status", NOW)
        assert "paused" in fake.sent[-1][1].lower()

        await copilot.command(s, "999", "/resume", NOW)
        await s.refresh(prefs_row)
        assert prefs_row.data.get("paused") is False

        # Buttons: shortlist m2, draft email for m1, queue outreach, and wrong-owner protection
        assert (
            await copilot.button(s, "stranger", f"ps:{m2.id}", NOW)
            == "This chat isn't connected any more."
        )
        assert await copilot.button(s, "999", f"ps:{m2.id}", NOW) == "Saved to your shortlist."
        await s.refresh(m2)
        assert m2.decision == "shortlisted"

        reply = await copilot.button(s, "999", f"pd:{m1.id}", NOW)
        assert reply == "Draft ready below."
        draft_msg = fake.sent[-1]
        assert "Draft to Acme Labs" in draft_msg[1]

        # Extract outreach id from the os:<id> callback button
        send_cb = draft_msg[2][0][0]["callback_data"]
        assert send_cb.startswith("os:")
        outreach_id = send_cb.split(":", 1)[1]
        assert "Queued:" in await copilot.button(s, "999", f"os:{outreach_id}", NOW)

        # Follow-up button fs / fx
        o_row = await s.get(Outreach, outreach_id)
        assert o_row is not None
        o_row.status, o_row.followup_status, o_row.followup_body = "sent", "ready", "Following up!"
        await s.commit()
        assert "Follow-up queued" in await copilot.button(s, "999", f"fs:{outreach_id}", NOW)
        assert o_row.followup_status == "queued"

        # A mailto: job without a CompanyContact row still populates to_address automatically
        j_mail = make_job(external_id="4", role="Infra Intern", company="MailCo", company_norm="mailco",
                          apply_kind="email", apply_url="mailto:jobs@mailco.in")  # fmt: skip
        s.add(j_mail)
        await s.flush()
        from app.services import outreach as outreach_service

        o_mail = await outreach_service.create(s, user, job_id=j_mail.id)
        assert o_mail.to_address == "jobs@mailco.in"


async def test_outcomes_computation_and_api(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox, "outcomes@example.com")
    user = await setup(client)

    async with SessionLocal() as s:
        sig = CompanySignal(
            company="Acme Labs",
            company_norm="acme",
            kind="funding",
            title="Acme Raises $5M",
            source="inc42",
            url="https://news.example/a",
            amount="$5M",
            published_at=NOW - timedelta(days=2),
            details={},
        )
        s.add(sig)
        await s.flush()

        # 5 sent outreach emails (meets MIN_FOR_RATE = 5), 2 replied (1 positive), 1 bounced
        for i in range(5):
            s.add(
                Outreach(
                    user_id=user.id,
                    company=f"Co {i}",
                    company_norm=f"co{i}",
                    signal_id=sig.id if i < 2 else None,
                    to_address=f"hr{i}@co.in",
                    subject="Hi",
                    body="Hello",
                    quality=85 if i < 3 else 65,
                    status="replied" if i < 2 else "sent",
                    sent_at=NOW - timedelta(days=4),
                    replied_at=NOW - timedelta(days=2) if i < 2 else None,
                    reply_kind="positive" if i == 0 else ("neutral" if i == 1 else ""),
                )
            )
        s.add(
            Outreach(
                user_id=user.id,
                company="Bounce Co",
                company_norm="bounce",
                to_address="bad@bounce.in",
                subject="Hi",
                body="Hello",
                quality=80,
                status="failed",
                sent_at=NOW - timedelta(days=3),
            )
        )
        j = make_job(role="API Intern", company="JobCo", company_norm="jobco")
        s.add(j)
        await s.flush()
        s.add(
            Application(
                user_id=user.id,
                job_id=j.id,
                company_norm=j.company_norm,
                source=j.source,
                channel="email",
                status="submitted",
                submitted_at=NOW - timedelta(days=1),
            )
        )
        await s.commit()

        res = await outcomes.compute(s, user.id, NOW)
        assert res.total.sent == 6
        assert res.total.replied == 2
        assert res.total.positive == 1
        assert res.total.rate == 33
        assert res.bounced == 1
        assert res.median_reply_days == 2.0

    resp = await client.get("/api/outcomes")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"]["sent"] == 6
    assert body["total"]["rate"] == 33
    assert len(body["weeks"]) == 8


async def test_prep_pack_and_cross_user_isolation(
    client: AsyncClient, outbox: MemoryTransport
) -> None:
    await signup_verified(client, outbox, "prep@example.com")
    user = await setup(client)

    async with SessionLocal() as s:
        s.add(
            CompanySignal(
                company="Acme Labs",
                company_norm="acme",
                kind="funding",
                title="Acme Labs Raises Seed Round",
                source="yourstory",
                url="https://news.example/acme-seed",
                amount="$2M",
                published_at=NOW - timedelta(days=5),
                details={},
            )
        )
        job = make_job(
            role="Backend Intern",
            company="Acme Labs",
            company_norm="acme",
            skills=["Python", "FastAPI", "Docker"],
            description="Build APIs in Python and FastAPI, deploy with Docker.",
        )
        s.add(job)
        await s.flush()
        match = Match(
            user_id=user.id,
            job_id=job.id,
            score=85,
            keyword_score=85,
            method="keyword",
            reasons={},
            profile_hash="p",
        )
        outreach = Outreach(
            user_id=user.id,
            company="Acme Labs",
            company_norm="acme",
            job_id=job.id,
            to_address="cto@acme.in",
            subject="Intern",
            body="Hi",
            status="replied",
            reply_kind="positive",
        )
        app_row = Application(
            user_id=user.id,
            job_id=job.id,
            company_norm=job.company_norm,
            source=job.source,
            channel="email",
            status="replied",
            reply_kind="positive",
        )
        s.add_all([match, outreach, app_row])
        await s.commit()
        o_id, a_id, m_id = str(outreach.id), str(app_row.id), str(match.id)

        pack = await prep.build(s, FACTS, "Acme Labs", "acme", job, NOW)
        assert pack.company == "Acme Labs"
        assert len(pack.news) == 1
        assert "Python" in pack.matched
        assert "Docker" in pack.missing
        assert len(pack.stories) >= 1
        assert any("new funding" in q.lower() for q in pack.ask_them)

    # Owner can fetch prep via outreach, application, and job; missing params returns 400
    assert (await client.get("/api/prep")).status_code == 400
    r_outreach = await client.get("/api/prep", params={"outreach": o_id})
    assert r_outreach.status_code == 200
    assert r_outreach.json()["company"] == "Acme Labs"
    assert r_outreach.json()["coding_topics"] == []  # no coding profile linked
    async with SessionLocal() as s:
        me = (await client.get("/api/auth/me")).json()["id"]
        s.add(CodingProfile(user_id=me, platform="codeforces", handle="a", rating=1200,
                            tags={"dp": 9, "greedy": 4}, synced_at=datetime.now(UTC)))  # fmt: skip
        await s.commit()
    topics = (await client.get("/api/prep", params={"outreach": o_id})).json()["coding_topics"]
    assert len(topics) == 3 and "dp" not in {t["key"] for t in topics}
    assert (await client.get("/api/prep", params={"application": a_id})).status_code == 200
    assert (await client.get(f"/api/matches/{m_id}")).status_code == 200

    # Student B cannot read Student A's prep or match
    await client.post("/api/auth/logout")
    await signup_verified(client, outbox, "other@example.com")
    assert (await client.get("/api/prep", params={"outreach": o_id})).status_code == 404
    assert (await client.get("/api/prep", params={"application": a_id})).status_code == 404
    assert (await client.get(f"/api/matches/{m_id}")).status_code == 404


async def test_telegram_plain_question_gets_jobs(
    client: AsyncClient, outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _fake_tg(monkeypatch)
    await signup_verified(client, outbox, "asha@example.com")
    user = await setup(client)
    async with SessionLocal() as s:
        await s.execute(
            update(UserSettings).where(UserSettings.user_id == user.id)
            .values(telegram_chat_id="999")
        )  # fmt: skip
        s.add(make_job(role="React Developer Intern", location="Pune", stipend_max=15000,
                       posted_at=datetime.now(UTC)))  # fmt: skip
        await s.commit()
        await copilot.answer(s, "999", "react internships in pune")
        await copilot.answer(s, "stranger", "react internships")
    (chat, text, _), (other, refused, _) = fake.sent
    assert chat == "999" and text.startswith("Showing “react” internships in Pune")
    assert "1. React Developer Intern at Acme Labs" in text
    assert other == "stranger" and "isn't connected" in refused
