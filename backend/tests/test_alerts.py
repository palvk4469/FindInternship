"""Following companies, saved searches, "new since your last visit" and instant alerts."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import AlertLog, Match, User, UserSettings, Watch
from app.services import telegram
from app.services.alerts import ALERT_GAP, MAX_PER_DAY, send_alerts
from app.services.harvest import is_due
from app.services.mail import MemoryTransport
from app.sources import SOURCES
from tests.conftest import signup_verified
from tests.matching_helpers import make_job

NOW = datetime.now(UTC)


async def add_job(**kw: Any) -> uuid.UUID:
    n = uuid.uuid4().hex[:8]
    kw.setdefault("external_id", n)
    kw.setdefault("url", f"https://example.com/j/{n}")
    kw.setdefault("first_seen", datetime.now(UTC))
    async with SessionLocal() as s:
        job = make_job(**kw)
        s.add(job)
        await s.commit()
        return job.id


async def the_user(email: str = "student@example.com") -> User:
    async with SessionLocal() as s:
        user = await s.scalar(select(User).where(User.email == email))
        assert user is not None
        return user


async def alert(user: User, now: datetime | None = None) -> int:
    async with SessionLocal() as s:
        return await send_alerts(s, user, now or datetime.now(UTC))


def alerts_in(outbox: MemoryTransport) -> list[Any]:
    return [
        m
        for m in outbox.outbox
        if "new job" in m["Subject"].lower() or m["Subject"].startswith("New:")
    ]


# ---- following and saved searches -------------------------------------------------------


async def test_follow_company_and_save_search(user_client: AsyncClient) -> None:
    await add_job(company="Razorpay Software Pvt Ltd")
    await add_job(company="Groww", role="Data Analyst Intern", workplace="remote")

    resp = await user_client.post("/api/watches", json={"company": "razorpay"})
    assert resp.status_code == 201, resp.text
    watch = resp.json()
    # Shown as listings spell it, with the number of open jobs.
    assert watch["company"] == "Razorpay Software Pvt Ltd" and watch["open_jobs"] == 1
    assert watch["label"] == "Razorpay Software Pvt Ltd"
    # Following twice keeps one.
    again = (await user_client.post("/api/watches", json={"company": "Razorpay"})).json()
    assert again["id"] == watch["id"]

    search = (
        await user_client.post(
            "/api/watches", json={"query": "analyst", "filters": {"workplace": "remote"}}
        )
    ).json()
    assert search["open_jobs"] == 1 and search["label"] == "“analyst”, remote"
    assert len((await user_client.get("/api/watches")).json()) == 2

    assert (await user_client.post("/api/watches", json={})).status_code == 422
    assert (
        await user_client.post("/api/watches", json={"query": "x", "bogus": 1})
    ).status_code == 422

    assert (await user_client.delete(f"/api/watches/{watch['id']}")).status_code == 204
    assert len((await user_client.get("/api/watches")).json()) == 1

    # The Jobs page can list one company's jobs.
    page = (await user_client.get("/api/jobs", params={"company": "groww"})).json()
    assert [j["company"] for j in page["items"]] == ["Groww"]


async def test_follow_limit(user_client: AsyncClient) -> None:
    for i in range(30):
        assert (
            await user_client.post("/api/watches", json={"query": f"term{i}"})
        ).status_code == 201
    assert (await user_client.post("/api/watches", json={"query": "one more"})).status_code == 409


async def test_watches_need_login(client: AsyncClient) -> None:
    assert (await client.get("/api/watches")).status_code == 401


# ---- new since your last visit ----------------------------------------------------------


async def test_new_since_last_visit(user_client: AsyncClient) -> None:
    await add_job(first_seen=NOW - timedelta(days=2))
    first = (await user_client.get("/api/jobs")).json()
    assert first["seen_at"] is None and first["new_count"] == 0
    assert (await user_client.post("/api/jobs/seen")).status_code == 204

    await add_job(company="Fresh Co", first_seen=datetime.now(UTC) + timedelta(seconds=1))
    page = (await user_client.get("/api/jobs")).json()
    assert page["seen_at"] is not None and page["new_count"] == 1
    only_new = (await user_client.get("/api/jobs", params={"since": page["seen_at"]})).json()
    assert [j["company"] for j in only_new["items"]] == ["Fresh Co"]


# ---- alerts -----------------------------------------------------------------------------


async def test_alert_for_followed_company(
    user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    await add_job(company="Razorpay", external_id="old", first_seen=NOW - timedelta(hours=1))
    await user_client.post("/api/watches", json={"company": "Razorpay"})
    user = await the_user()
    assert await alert(user) == 0  # listed before following: not news

    await add_job(company="Razorpay", role="SDE Intern", stipend_text="₹40,000 /month",
                  first_seen=datetime.now(UTC) + timedelta(seconds=1))  # fmt: skip
    assert await alert(user) == 1
    [msg] = alerts_in(outbox)
    assert msg["Subject"] == "New: SDE Intern at Razorpay"
    body = msg.get_body(preferencelist=("plain",)).get_content()
    assert "You follow Razorpay" in body and "₹40,000 /month" in body and "/jobs?new=1" in body

    # Never twice for the same job, even after the gap.
    later = datetime.now(UTC) + ALERT_GAP + timedelta(minutes=1)
    assert await alert(user, later) == 0


async def test_alert_for_strong_match_and_grouping(
    user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    user = await the_user()
    async with SessionLocal() as s:
        for i, score in enumerate((90, 75, 20)):  # 20 is below the student's threshold
            job = make_job(external_id=f"m{i}", url=f"https://example.com/m/{i}",
                           company=f"Company {i}", first_seen=datetime.now(UTC))  # fmt: skip
            s.add(job)
            await s.flush()
            s.add(Match(user_id=user.id, job_id=job.id, score=score, keyword_score=score,
                        method="llm:test", reasons={}, profile_hash="x"))  # fmt: skip
        await s.commit()
    assert await alert(user) == 2
    [msg] = alerts_in(outbox)
    assert msg["Subject"] == "2 new jobs for you: Company 0, Company 1"
    body = msg.get_body(preferencelist=("plain",)).get_content()
    assert body.index("90% match") < body.index("75% match")


async def test_alerts_spacing_cap_and_switches(
    user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    await user_client.post("/api/watches", json={"query": "backend"})
    user = await the_user()
    start = datetime.now(UTC) + timedelta(seconds=1)

    await add_job(external_id="a", first_seen=start)
    assert await alert(user, start) == 1
    await add_job(external_id="b", first_seen=start + timedelta(seconds=1))
    assert await alert(user, start + timedelta(minutes=5)) == 0  # too soon: waits
    assert await alert(user, start + ALERT_GAP + timedelta(seconds=2)) == 1

    # Daily cap.
    async with SessionLocal() as s:
        for i in range(MAX_PER_DAY):
            job = make_job(external_id=f"cap{i}", url=f"https://example.com/c/{i}")
            s.add(job)
            await s.flush()
            s.add(AlertLog(user_id=user.id, job_id=job.id, sent_at=start + timedelta(minutes=i)))
        await s.commit()
    await add_job(external_id="c", first_seen=start + timedelta(hours=2))
    assert await alert(user, start + timedelta(hours=3)) == 0

    # Turned off.
    settings = (await user_client.put("/api/settings", json={"alerts_enabled": False})).json()
    assert settings["alerts_enabled"] is False
    assert await alert(user, start + timedelta(days=2)) == 0


# ---- Telegram ---------------------------------------------------------------------------


class FakeTelegram:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []
        self.updates: list[dict[str, Any]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content or b"{}")
        if request.url.path.endswith("/getUpdates"):
            return httpx.Response(200, json={"ok": True, "result": self.updates})
        self.sent.append(payload)
        return httpx.Response(200, json={"ok": True, "result": {}})


@pytest.fixture
def fake_telegram(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(get_settings(), "telegram_bot_token", "123:test")
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "FindInternTestBot")
    fake = FakeTelegram()
    telegram.set_transport(httpx.MockTransport(fake.handler))
    yield fake
    telegram.set_transport(None)


def update(update_id: int, chat_id: int, text: str, chat_type: str = "private") -> dict[str, Any]:
    return {"update_id": update_id,
            "message": {"chat": {"id": chat_id, "type": chat_type}, "text": text}}  # fmt: skip


async def test_telegram_link_alert_and_stop(
    user_client: AsyncClient, outbox: MemoryTransport, fake_telegram: FakeTelegram
) -> None:
    settings = (await user_client.get("/api/settings")).json()
    assert settings["telegram_available"] and not settings["telegram_connected"]
    url = (await user_client.post("/api/settings/telegram/link")).json()["url"]
    assert url.startswith("https://t.me/FindInternTestBot?start=")
    code = url.split("start=")[1]

    fake_telegram.updates = [
        update(10, 555, "/start wrong-code"),
        update(11, 777, f"/start {code}", chat_type="group"),  # groups are ignored
        update(12, 555, f"/start {code}"),
    ]
    async with SessionLocal() as s:
        assert await telegram.poll_updates(s, 0) == 13
    assert "expired" in fake_telegram.sent[0]["text"]
    assert "Connected" in fake_telegram.sent[1]["text"]
    assert (await user_client.get("/api/settings")).json()["telegram_connected"] is True

    # Alerts go to Telegram too; email can be turned off on its own.
    await user_client.put("/api/settings", json={"alerts_email": False})
    await user_client.post("/api/watches", json={"company": "Acme Labs"})
    await add_job(first_seen=datetime.now(UTC) + timedelta(seconds=1))
    assert await alert(await the_user()) == 1
    assert alerts_in(outbox) == []
    assert "Backend Developer Intern at Acme Labs" in fake_telegram.sent[-1]["text"]

    # The code works once.
    fake_telegram.updates = [update(13, 999, f"/start {code}"), update(14, 555, "/stop")]
    async with SessionLocal() as s:
        await telegram.poll_updates(s, 13)
    async with SessionLocal() as s:
        row = await s.get(UserSettings, (await the_user()).id)
        assert row is not None and row.telegram_chat_id == ""


async def test_telegram_needs_a_bot(user_client: AsyncClient) -> None:
    assert (await user_client.get("/api/settings")).json()["telegram_available"] is False
    assert (await user_client.post("/api/settings/telegram/link")).status_code == 400


# ---- faster harvesting ------------------------------------------------------------------


async def test_board_sources_are_hourly() -> None:
    from app.models import SourceState

    state = SourceState(name="greenhouse", enabled=True, last_run_at=NOW)
    # The hourly check runs a few seconds "early" relative to a source that ran after another.
    assert is_due(SOURCES["greenhouse"], state, NOW + timedelta(minutes=59, seconds=50))
    assert not is_due(SOURCES["greenhouse"], state, NOW + timedelta(minutes=30))
    assert not is_due(SOURCES["internshala"], state, NOW + timedelta(hours=1))


async def test_new_jobs_trigger_matching_now(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.models import HarvestRun
    from app.workers import main as worker
    from tests.test_worker_offload import FakeRedis

    calls: list[str] = []

    async def fake_harvest(name: str) -> HarvestRun:
        return HarvestRun(source=name, status="ok", found=3, new=1 if name == "lever" else 0,
                          duplicates=0)  # fmt: skip

    async def fake_match_all(ctx: dict[str, Any]) -> int:
        calls.append("match_all")
        return 0

    monkeypatch.setattr(worker, "_harvest", fake_harvest)
    monkeypatch.setattr(worker, "_match_everyone", fake_match_all)
    ctx: dict[str, Any] = {"redis": FakeRedis()}  # no offload worker online
    assert (await worker.harvest_source(ctx, "greenhouse")).startswith("greenhouse: ok")
    assert calls == []
    await worker.harvest_source(ctx, "lever")
    assert calls == ["match_all"]
    await worker.harvest_due(ctx)  # nothing has run yet, so every source is due
    assert calls == ["match_all", "match_all"]


async def test_export_includes_following(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox, "exp@example.com")
    await client.post("/api/watches", json={"company": "Notion"})
    data = (await client.get("/api/account/export")).json()
    assert data["following"][0]["company"] == "Notion"
    async with SessionLocal() as s:
        assert await s.scalar(select(Watch)) is not None
