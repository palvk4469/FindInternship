"""Applications finished on a job site move along from that site's emails, and the best of
those matches get a cover letter before the student taps Apply."""

import imaplib
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update

from app.db import SessionLocal
from app.models import Application, Profile, TailoredResume, User
from app.services import replies
from app.services.applying.service import PREDRAFT_TOP, predraft
from app.services.mail import MemoryTransport, platforms
from app.services.mail import imap as imap_module
from app.services.mail.imap import ImapConfig
from app.services.mail.platforms import PlatformMail, classify, fetch_platform_mail_blocking
from tests.matching_helpers import make_job
from tests.test_applications import add_jobs, email_job, match_ids, setup

NOW = datetime.now(UTC)


def portal_job(company: str, role: str = "Backend Developer Intern") -> Any:
    return make_job(company=company, role=role, apply_kind="portal", source="internshala",
                    apply_url=f"https://internshala.com/internship/detail/{company.lower()}")  # fmt: skip


def test_classify() -> None:
    assert (
        classify("Application submitted", "You have successfully applied to Acme Labs") == "applied"
    )
    assert classify("Thank you for applying to Acme Labs", "") == "applied"
    assert (
        classify("Congratulations! You have been shortlisted", "Acme Labs shortlisted you")
        == "shortlisted"
    )
    assert (
        classify(
            "Update on your application",
            "Acme Labs has invited you to an interview. Your application for Backend",
        )
        == "shortlisted"
    )
    assert (
        classify("Update on your application to Acme Labs", "Unfortunately you were not selected")
        == "rejected"
    )
    assert (
        classify("Your application status", "Acme Labs has not shortlisted your application")
        == "rejected"
    )
    assert classify("Congratulations, you have been hired!", "Acme Labs selected you") == "offer"
    # Alerts, promotions and tips name companies too: never acted on.
    assert classify("10 new internships for you", "Acme Labs is hiring. Apply now!") is None
    assert classify("Interview tips for freshers", "shortlisted candidates do this") is None
    assert classify("Hello from Internshala", "We have a new feature") is None


def test_text_of_an_html_email() -> None:
    msg = EmailMessage()
    msg["Subject"] = "Application submitted"
    msg.set_content(
        "<html><style>p{}</style><p>You&#39;ve applied to <b>Acme&nbsp;Labs</b></p>", subtype="html"
    )
    assert platforms.to_text(msg) == "You've applied to Acme Labs"


class FakeIMAP:
    """Just enough of imaplib.IMAP4_SSL: a SEARCH by sender and a FETCH of the whole message."""

    messages: dict[bytes, bytes] = {}
    calls: list[str] = []

    def __init__(self, host: str, port: int, timeout: int = 0) -> None:
        pass

    def login(self, user: str, password: str) -> None:
        pass

    def select(self, mailbox: str, readonly: bool = False) -> tuple[str, list[bytes]]:
        assert readonly
        return "OK", [b"3"]

    def uid(self, command: str, *args: str) -> tuple[str, list[Any]]:
        self.calls.append(f"{command} {' '.join(args)}")
        if command == "SEARCH":
            domain = args[0].split('FROM "')[1].rstrip('"')
            hits = [
                uid
                for uid, raw in self.messages.items()
                if f"@{domain}".encode() in raw.split(b"\n")[0]
            ]
            return "OK", [b" ".join(hits)]
        uid, what = args
        assert what.startswith("(BODY.PEEK[]")  # never marks anything as read
        return "OK", [
            (b"%s (UID %s BODY[] {1}" % (uid.encode(), uid.encode()), self.messages[uid.encode()]),
            b")",
        ]

    def logout(self) -> None:
        pass


def test_reader_opens_only_job_site_mail(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeIMAP.messages = {
        b"1": b"From: Internshala <student@internshala.com>\nSubject: =?utf-8?q?Application_submitted?=\n"
              b"Date: Mon, 07 Dec 2026 10:00:00 +0530\n\nYou have successfully applied to Acme Labs.",
        b"2": b"From: friend@gmail.com\nSubject: dinner?\n\nPrivate message, never read.",
        b"3": b"From: Naukri <jobs@naukri.com>\nSubject: Application sent\n\nYour application to Pixel was sent.",
    }  # fmt: skip
    FakeIMAP.calls = []
    monkeypatch.setattr(imaplib, "IMAP4_SSL", FakeIMAP)
    got = fetch_platform_mail_blocking(
        ImapConfig("imap.gmail.com", 993, "a@gmail.com", "x"), NOW - timedelta(days=3)
    )
    assert [(m.site, m.subject) for m in got] == [
        ("Internshala", "Application submitted"),
        ("Naukri", "Application sent"),
    ]
    fetched = [c for c in FakeIMAP.calls if c.startswith("FETCH")]
    assert all(" 2 " not in f" {c} " for c in fetched)  # the private message was never opened


async def _tracking_on(client: AsyncClient) -> None:
    imap_module.set_fetcher(lambda cfg, ours, since: [], login=lambda cfg: None)
    assert (await client.post("/api/settings/imap/test")).status_code == 200


async def test_job_site_emails_move_applications_along(
    user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    user = await setup(user_client)
    await add_jobs(portal_job("Acme Labs"), portal_job("Pixel Works", "Python Developer Intern"),
                   portal_job("Quiet Co", "Data Analyst Intern"))  # fmt: skip
    ids = await match_ids(user)
    apps = {}
    for role in ("Backend Developer Intern", "Python Developer Intern", "Data Analyst Intern"):
        apps[role] = (
            await user_client.post("/api/applications", json={"match_id": ids[role]})
        ).json()["id"]

    inbox = [
        PlatformMail("Internshala", "Application submitted", "You have successfully applied to Acme Labs for Backend Developer", NOW),
        PlatformMail("Internshala", "Congratulations! You have been shortlisted", "Acme Labs has shortlisted you.", NOW + timedelta(minutes=5)),
        PlatformMail("Internshala", "Update on your application", "Unfortunately Pixel Works did not select you this time.", NOW),
        PlatformMail("Internshala", "25 new internships for you", "Quiet Co is hiring. Apply now!", NOW),
        PlatformMail("Internshala", "Application submitted", "You have applied to Someone Else.", NOW),
    ]  # fmt: skip
    seen: list[datetime] = []

    def fetch(cfg: ImapConfig, since: datetime) -> list[PlatformMail]:
        seen.append(since)
        return inbox

    await _tracking_on(user_client)
    platforms.set_platform_fetcher(fetch)
    try:
        async with SessionLocal() as s:
            assert (
                await replies.sync_all(s, NOW + timedelta(hours=1)) == 3
            )  # applied, shortlisted, no
            # Seeing the same emails again changes nothing.
            assert await replies.sync_all(s, NOW + timedelta(hours=2)) == 0
    finally:
        platforms.set_platform_fetcher(None)
        imap_module.set_fetcher(None)
    assert seen
    got = {r: (await user_client.get(f"/api/applications/{a}")).json() for r, a in apps.items()}
    acme, pixel, quiet = (
        got["Backend Developer Intern"],
        got["Python Developer Intern"],
        got["Data Analyst Intern"],
    )
    assert (acme["status"], acme["reply_kind"]) == ("replied", "positive")
    assert [e["note"] for e in acme["events"]][-2:] == [
        "Internshala confirmed your application.",
        "Internshala shortlisted you.",
    ]
    assert (pixel["status"], pixel["result"]) == ("submitted", "rejected")
    assert quiet["status"] == "needs_action"  # a job alert naming the company is ignored
    assert any("Acme Labs replied" in m["Subject"] for m in outbox.outbox)


async def test_tracking_needs_no_inbox_access_without_job_site_applications(
    user_client: AsyncClient,
) -> None:
    await setup(user_client)
    await _tracking_on(user_client)

    def fetch(cfg: ImapConfig, since: datetime) -> list[PlatformMail]:
        raise AssertionError("nothing to track: the inbox isn't opened")

    platforms.set_platform_fetcher(fetch)
    try:
        async with SessionLocal() as s:
            assert await replies.sync_all(s, NOW) == 0
    finally:
        platforms.set_platform_fetcher(None)
        imap_module.set_fetcher(None)


async def test_best_job_site_matches_get_a_letter_before_the_tap(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.api.applications

    async def record(function: str, *args: object) -> None:
        pass

    user = await setup(user_client)
    await add_jobs(*[portal_job(f"Company {n}") for n in "ABCDEFG"],
                   email_job(company="Mail Co", role="Backend Intern"))  # fmt: skip
    await match_ids(user)
    async with SessionLocal() as s:
        # Unconfirmed facts are fine for letters the student pastes themselves.
        await s.execute(update(Profile).values(facts_confirmed_at=None))
        await s.commit()
        db_user = await s.get(User, user.id)
        assert db_user is not None
        assert await predraft(s, db_user, NOW) == 2  # a few per run, for the AI's rate limits
        assert await predraft(s, db_user, NOW, per_run=10) == PREDRAFT_TOP - 2
        assert await predraft(s, db_user, NOW, per_run=10) == 0  # the day's allowance is used
        letters = list(await s.scalars(select(TailoredResume)))
    assert len(letters) == PREDRAFT_TOP

    page = (await user_client.get("/api/matches", params={"page_size": 50})).json()
    ready = [m for m in page["items"] if m["cover_letter"]]
    assert len(ready) == PREDRAFT_TOP and all(m["job"]["apply_kind"] == "portal" for m in ready)
    assert all(m["cover_letter"].startswith("Dear ") for m in ready)

    # Applying copies the letter at once: nothing left for the worker to write.
    monkeypatch.setattr(app.api.applications, "enqueue", record)
    created = (
        await user_client.post("/api/applications", json={"match_id": ready[0]["id"]})
    ).json()
    assert created["body"] == ready[0]["cover_letter"]
    async with SessionLocal() as s:
        row = await s.get(Application, created["id"])
        assert row is not None and row.attachment_path


async def test_matching_queues_the_letters_separately(user_client: AsyncClient) -> None:
    """Letters are LLM calls: they run in their own job, not inside matching's heavy slot."""
    from app.workers import main as worker

    user = await setup(user_client)
    queued: list[tuple[str, tuple[object, ...], dict[str, object]]] = []

    class Redis:
        async def enqueue_job(self, name: str, *args: object, **kw: object) -> None:
            queued.append((name, args, kw))

    await worker.match_user({"redis": Redis()}, str(user.id))
    assert queued == [
        ("predraft_letters", (str(user.id),), {"_job_id": f"predraft_letters:{user.id}"})
    ]
    assert await worker.predraft_letters({}, str(user.id)) == 0  # no job-site matches yet
