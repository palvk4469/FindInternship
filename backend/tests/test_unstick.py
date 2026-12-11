"""Students who got stuck at setup: a scanned resume, no resume at all, or an empty profile."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update

import app.api.resumes
import app.services.resume.scanned
from app.db import SessionLocal
from app.models import Profile, Resume, User, UserSettings
from app.schemas.profile import ProfileFacts
from app.services.mail import MemoryTransport
from app.services.resume.backfill import fill_empty_profiles
from app.services.resume.scanned import read_scanned
from app.services.setup_reminder import send_setup_reminders
from tests.conftest import RESUME_LINES, make_pdf, signup_verified

SCAN = make_pdf(["Asha"])  # too little text: read as a scan


async def upload(client: AsyncClient, data: bytes) -> dict[str, Any]:
    resp = await client.post(
        "/api/resumes", files={"file": ("resume.pdf", data, "application/pdf")}
    )
    assert resp.status_code == 201, resp.text
    return dict(resp.json())


def gemini_reads(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    async def fake(user_settings: object, user_id: uuid.UUID, data: bytes) -> str:
        return text

    monkeypatch.setattr(app.api.resumes, "can_read_scans", lambda _settings: True)
    monkeypatch.setattr(app.services.resume.scanned, "read_scanned_pdf", fake)


async def test_a_scan_is_read_and_fills_the_profile(
    user_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    enqueued: list[tuple[str, tuple[object, ...]]],
) -> None:
    gemini_reads(monkeypatch, "\n".join(RESUME_LINES))
    resume = await upload(user_client, SCAN)
    assert resume["status"] == "reading" and not resume["error"]
    assert ("read_scanned_resume", (resume["id"],)) in enqueued

    async with SessionLocal() as s:
        assert await read_scanned(s, uuid.UUID(resume["id"])) == "heuristic"
    listed = (await user_client.get("/api/resumes")).json()[0]
    assert listed["status"] == "extracted"
    facts = ProfileFacts.model_validate((await user_client.get("/api/profile")).json()["facts"])
    assert facts.skills  # filled at once, like a text resume
    assert any(name == "match_user" for name, _ in enqueued)
    # Reading it again keeps the text Gemini read (the file itself still has none).
    resp = await user_client.post(
        f"/api/resumes/{resume['id']}/extract", params={"method": "basic"}
    )
    assert resp.status_code == 200


async def test_an_unreadable_scan_asks_for_a_text_pdf(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    gemini_reads(monkeypatch, "Asha")
    resume = await upload(user_client, SCAN)
    async with SessionLocal() as s:
        assert await read_scanned(s, uuid.UUID(resume["id"])) == "unreadable"
    listed = (await user_client.get("/api/resumes")).json()[0]
    assert listed["status"] == "needs_review" and "scanned" in listed["error"]


async def test_a_scan_left_waiting_is_queued_again(
    user_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    enqueued: list[tuple[str, tuple[object, ...]]],
) -> None:
    gemini_reads(monkeypatch, "")
    resume = await upload(user_client, SCAN)
    enqueued.clear()
    await user_client.get("/api/resumes")
    assert enqueued == []  # still fresh
    async with SessionLocal() as s:
        await s.execute(update(Resume).values(updated_at=datetime.now(UTC) - timedelta(hours=1)))
        await s.commit()
    await user_client.get("/api/resumes")
    assert enqueued == [("read_scanned_resume", (resume["id"],))]


async def _verified_ago(email: str, hours: float) -> None:
    async with SessionLocal() as s:
        await s.execute(
            update(User).where(User.email == email)
            .values(verified_at=datetime.now(UTC) - timedelta(hours=hours))
        )  # fmt: skip
        await s.commit()


def _reminders(outbox: MemoryTransport) -> list[str]:
    return [m["To"] for m in outbox.outbox if "upload your resume" in m["Subject"]]


async def test_one_reminder_to_upload_a_resume(
    client: AsyncClient, outbox: MemoryTransport
) -> None:
    for email in ("new@example.com", "waiting@example.com", "quiet@example.com",
                  "optout@example.com", "done@example.com"):  # fmt: skip
        await signup_verified(client, outbox, email)
    await _verified_ago("new@example.com", 3)  # too soon
    for email in ("waiting@example.com", "optout@example.com", "done@example.com"):
        await _verified_ago(email, 30)
    await _verified_ago("quiet@example.com", 100)  # gone quiet: not chased
    async with SessionLocal() as s:
        optout = await s.scalar(select(User.id).where(User.email == "optout@example.com"))
        await s.execute(
            update(UserSettings).where(UserSettings.user_id == optout).values(digest_enabled=False)
        )
        done = await s.scalar(select(User.id).where(User.email == "done@example.com"))
        s.add(Resume(user_id=done, label="cv", filename="cv.pdf", storage_path="x",
                     size_bytes=1, sha256="0" * 64))  # fmt: skip
        await s.commit()

    async with SessionLocal() as s:
        assert await send_setup_reminders(s) == 1
    assert _reminders(outbox) == ["waiting@example.com"]
    async with SessionLocal() as s:
        assert await send_setup_reminders(s) == 0  # only ever once
    assert len(_reminders(outbox)) == 1


async def test_fill_empty_profiles(
    user_client: AsyncClient, enqueued: list[tuple[str, tuple[object, ...]]]
) -> None:
    resume = await upload(user_client, make_pdf(RESUME_LINES))
    await user_client.post(f"/api/resumes/{resume['id']}/extract", params={"method": "basic"})
    async with SessionLocal() as s:  # as the bug left it: read, but the profile empty
        await s.execute(update(Profile).values(facts={}))
        await s.commit()

    async with SessionLocal() as s:
        assert len(await fill_empty_profiles(s, dry_run=True)) == 1
    profile = (await user_client.get("/api/profile")).json()
    assert not ProfileFacts.model_validate(profile["facts"]).skills  # dry run changed nothing

    async with SessionLocal() as s:
        assert len(await fill_empty_profiles(s)) == 1
    profile = (await user_client.get("/api/profile")).json()
    assert ProfileFacts.model_validate(profile["facts"]).skills
    async with SessionLocal() as s:
        assert await fill_empty_profiles(s) == []  # filled profiles are left alone
