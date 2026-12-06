"""Follow-ups in the same thread, and noticing replies (read-only) in the student's inbox."""

import email
import imaplib
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Application, Job, Outreach
from app.services import replies
from app.services.mail import MemoryTransport, OutgoingEmail, SMTPConfig
from app.services.mail import imap as imap_module
from app.services.mail.imap import (
    ImapConfig,
    Reply,
    classify,
    fetch_replies_blocking,
    imap_host_for,
)
from app.services.mail.sender import build_message
from app.services.outreach import dispatch_due, followup
from tests.test_applications import sent_to, setup
from tests.test_outreach import seed

NOW = datetime.now(UTC)


def test_thread_headers() -> None:
    cfg = SMTPConfig(host="smtp.example.com", port=587, username="a@example.com", password="x",
                     starttls=True, from_address="a@example.com")  # fmt: skip
    msg = build_message(cfg, OutgoingEmail(to="b@example.com", subject="Re: Hi", text="x",
                                           in_reply_to="<2@x>", references=["<1@x>", "<2@x>"]))  # fmt: skip
    assert msg["In-Reply-To"] == "<2@x>" and msg["References"] == "<1@x> <2@x>"


def test_classify_and_hosts() -> None:
    def kind(headers: str, body: str = "") -> str:
        return classify(email.message_from_string(headers + "\n\n"), body)

    assert (
        kind(
            "From: Priya <priya@acme.in>\nSubject: Re: Intern",
            "Sure, can you do a call Tuesday? Here's my calendly.",
        )
        == "positive"
    )
    assert (
        kind(
            "From: p@acme.in\nSubject: Re: Intern",
            "Thanks, but unfortunately we're not hiring interns now.",
        )
        == "negative"
    )
    assert (
        kind(
            "From: p@acme.in\nSubject: Re: Intern",
            "Thanks for reaching out!\n\nOn Mon, Dec 7 Asha wrote:\n> would you be open to an interview",
        )
        == "neutral"
    )
    assert kind("From: p@acme.in\nSubject: Automatic reply: Intern") == "auto"
    assert kind("From: p@acme.in\nAuto-Submitted: auto-replied\nSubject: Re: Intern") == "auto"
    assert (
        kind(
            "From: Mail Delivery Subsystem <mailer-daemon@googlemail.com>\nSubject: Delivery Status Notification (Failure)"
        )
        == "bounce"
    )
    assert imap_host_for("smtp.gmail.com") == "imap.gmail.com"
    assert imap_host_for("smtp.zoho.in") == "imap.zoho.in"
    assert imap_host_for("smtp-mail.outlook.com") == "outlook.office365.com"


class FakeIMAP:
    """Just enough of imaplib.IMAP4_SSL for the reply reader."""

    messages: dict[bytes, tuple[str, str]] = {}
    calls: list[str] = []

    def __init__(self, host: str, port: int, timeout: int = 0) -> None:
        self.host = host

    def login(self, user: str, password: str) -> None:
        if password != "app-password":
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")

    def select(self, mailbox: str, readonly: bool = False) -> tuple[str, list[bytes]]:
        assert readonly  # never changes the inbox, not even "seen" flags
        return "OK", [b"3"]

    def uid(self, command: str, *args: str) -> tuple[str, list[Any]]:
        self.calls.append(f"{command} {' '.join(args)}")
        if command == "SEARCH":
            return "OK", [b" ".join(self.messages)]
        uids, what = args
        rows: list[Any] = []
        for uid in uids.split(","):
            headers, body = self.messages[uid.encode()]
            part = headers if "HEADER" in what else body
            rows += [(b"%s (UID %s BODY[] {1}" % (uid.encode(), uid.encode()), part.encode()), b")"]
        return "OK", rows

    def logout(self) -> None:
        pass


def test_reader_matches_only_our_threads(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeIMAP.messages = {
        b"1": ("From: priya@acme.in\nSubject: Re: Internship\nIn-Reply-To: <ours-1@gmail.com>\n"
               "Date: Mon, 07 Dec 2026 10:00:00 +0530\n", "Happy to chat, are you free on Friday?"),
        b"2": ("From: friend@gmail.com\nSubject: dinner?\n", "Private message, never read."),
        b"3": ("From: Mail Delivery Subsystem <mailer-daemon@googlemail.com>\n"
               "Subject: Delivery Status Notification (Failure)\n",
               "Address not found.\nMessage-ID: <ours-2@gmail.com>"),
        b"4": ("From: hr@pixel.co\nSubject: Automatic reply: hello\nReferences: <ours-3@gmail.com>\n", "Away."),
    }  # fmt: skip
    FakeIMAP.calls = []
    monkeypatch.setattr(imaplib, "IMAP4_SSL", FakeIMAP)
    cfg = ImapConfig("imap.gmail.com", 993, "asha@gmail.com", "app-password")
    got = fetch_replies_blocking(cfg, {"<ours-1@gmail.com>", "<ours-2@gmail.com>",
                                       "<ours-3@gmail.com>"}, NOW - timedelta(days=3))  # fmt: skip
    assert {(r.answers, r.kind) for r in got} == {
        ("<ours-1@gmail.com>", "positive"), ("<ours-2@gmail.com>", "bounce"),
        ("<ours-3@gmail.com>", "auto"),
    }  # fmt: skip
    assert not any(
        c.startswith("FETCH 2 (BODY.PEEK[TEXT]") for c in FakeIMAP.calls
    )  # unrelated mail unread


async def sent_outreach(client: AsyncClient) -> Outreach:
    await setup(client)
    await seed()
    o = (await client.post("/api/outreach", json={"company": "Acme Labs"})).json()
    await client.post(f"/api/outreach/{o['id']}/send", json={"override_quality": True})
    async with SessionLocal() as s:
        await dispatch_due(s, NOW + timedelta(minutes=5))
        row = await s.get(Outreach, o["id"])
        assert row is not None and row.status == "sent"
        return row


async def test_followups_in_the_same_thread(
    user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    o = await sent_outreach(user_client)
    assert o.thread_refs == [o.message_id] and o.next_followup_at is not None
    first_due = o.next_followup_at
    async with SessionLocal() as s:
        assert await followup.prepare_due(s, first_due - timedelta(hours=1)) == 0
        assert await followup.prepare_due(s, first_due) == 1
    row = (await user_client.get(f"/api/outreach/{o.id}")).json()
    assert row["followup_status"] == "ready" and "back to the top" in row["followup_body"]
    assert any("follow-up to Acme Labs is ready" in m["Subject"] for m in outbox.outbox)

    ok = await user_client.post(
        f"/api/outreach/{o.id}/followup", json={"body": "Hi again! Any thoughts?"}
    )
    assert ok.json()["followup_status"] == "queued"
    async with SessionLocal() as s:
        assert await followup.dispatch_due(s, first_due + timedelta(minutes=1)) == {"sent": 1}
    nudge = sent_to(outbox, "careers@acme.example")[-1]
    assert nudge["Subject"].startswith("Re: ") and nudge["In-Reply-To"] == o.message_id
    assert "Hi again!" in nudge.get_content()
    async with SessionLocal() as s:
        row2 = await s.get(Outreach, o.id)
        assert row2 is not None and row2.followups_sent == 1 and len(row2.thread_refs) == 2
        assert row2.next_followup_at is not None
        second_due = row2.next_followup_at

    await user_client.patch(f"/api/outreach/{o.id}", json={"auto_followup": True})
    async with SessionLocal() as s:
        await followup.prepare_due(s, second_due)
        await followup.dispatch_due(s, second_due + timedelta(minutes=1))
        row3 = await s.get(Outreach, o.id)
        assert row3 is not None and row3.followups_sent == 2 and row3.next_followup_at is None
        assert await followup.prepare_due(s, second_due + timedelta(days=30)) == 0  # two at most
    last = sent_to(outbox, "careers@acme.example")[-1]
    assert "Last note from me" in last.get_content()
    assert row2.thread_refs[-1] in last["References"]


async def test_reply_stops_followups_and_notifies(
    user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    o = await sent_outreach(user_client)
    async with SessionLocal() as s:
        job_id = await s.scalar(select(Job.id))
        assert job_id is not None
        app_row = Application(user_id=o.user_id, job_id=job_id, company_norm="acme",
                              source="internshala", channel="email", status="submitted",
                              message_id="<app-1@gmail.com>", submitted_at=NOW)  # fmt: skip
        s.add(app_row)
        await s.commit()
        app_id = app_row.id

    seen: list[set[str]] = []

    def inbox(cfg: ImapConfig, ours: set[str], since: datetime) -> list[Reply]:
        seen.append(ours)
        assert cfg.host == "imap.gmail.com" and cfg.password == "app-password"
        return [Reply(o.message_id, "positive", NOW), Reply("<app-1@gmail.com>", "negative", NOW),
                Reply("<someone-else@x>", "positive", NOW)]  # fmt: skip

    imap_module.set_fetcher(inbox, login=lambda cfg: None)
    try:
        test = await user_client.post("/api/settings/imap/test")
        assert test.status_code == 200 and "imap.gmail.com" in test.json()["message"]
        assert (await user_client.get("/api/settings")).json()["imap_enabled"] is True
        async with SessionLocal() as s:
            assert await replies.sync_all(s, NOW + timedelta(hours=1)) == 2
    finally:
        imap_module.set_fetcher(None)
    assert seen and o.message_id in seen[0] and "<app-1@gmail.com>" in seen[0]
    row = (await user_client.get(f"/api/outreach/{o.id}")).json()
    assert row["status"] == "replied" and row["reply_kind"] == "positive"
    assert row["next_followup_at"] is None
    async with SessionLocal() as s:
        app_after = await s.get(Application, app_id)
        assert app_after is not None and app_after.status == "replied"
        assert app_after.reply_kind == "negative"
        assert await followup.prepare_due(s, NOW + timedelta(days=5)) == 0
    assert any("Acme Labs replied" in m["Subject"] for m in outbox.outbox)
    sent = (await user_client.get("/api/applications?group=sent")).json()
    assert [(a["status"], a["reply_kind"]) for a in sent["items"]] == [("replied", "negative")]


async def test_bad_inbox_login_turns_tracking_off(user_client: AsyncClient) -> None:
    await setup(user_client)

    def refuse(cfg: ImapConfig) -> None:
        raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")

    imap_module.set_fetcher(None, login=refuse)
    try:
        bad = await user_client.post("/api/settings/imap/test")
    finally:
        imap_module.set_fetcher(None)
    assert bad.status_code == 400 and "AUTHENTICATIONFAILED" in bad.json()["detail"]
    settings = (await user_client.get("/api/settings")).json()
    assert settings["imap_enabled"] is False and settings["imap_error"]


async def test_mark_replied_by_hand(user_client: AsyncClient) -> None:
    o = await sent_outreach(user_client)
    row = (await user_client.post(f"/api/outreach/{o.id}/replied")).json()
    assert row["status"] == "replied" and row["next_followup_at"] is None
    skip = await user_client.delete(f"/api/outreach/{o.id}/followup")
    assert skip.status_code == 200
