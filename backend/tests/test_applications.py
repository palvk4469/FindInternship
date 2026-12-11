import re
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

import aiosmtplib
import pytest
from httpx import AsyncClient
from sqlalchemy import select, update

from app.db import SessionLocal
from app.models import Application, Job, Match, Profile, User, UserSettings
from app.security import encrypt_secret
from app.services import mail
from app.services.applying.auto import auto_apply
from app.services.applying.digest import build_and_send, is_due
from app.services.applying.dispatch import dispatch_due
from app.services.applying.service import existing_application
from app.services.mail import MemoryTransport, SMTPConfig
from app.services.matching.engine import run_matching
from tests.matching_helpers import FACTS, make_job

PREFS = {"roles": ["Backend Intern"], "job_types": ["internship"], "graduation_year": 2026}
STUDENT_MAIL = "asha@gmail.com"


async def setup(client: AsyncClient, *, prefs: dict | None = None, smtp: bool = True) -> User:
    await client.put("/api/profile", json={"full_name": "Asha Verma", "phone": "+91 98765 43210"})
    await client.put("/api/profile/facts", json={"facts": FACTS.model_dump(), "confirm": True})
    await client.put("/api/preferences", json={**PREFS, **(prefs or {})})
    async with SessionLocal() as s:
        user = await s.scalar(select(User))
        assert user is not None
        if smtp:
            await s.execute(
                update(UserSettings).where(UserSettings.user_id == user.id).values(
                    smtp_host="smtp.gmail.com", smtp_port=587, smtp_username=STUDENT_MAIL,
                    smtp_password_enc=encrypt_secret("app-password"), smtp_from_name="Asha Verma",
                    smtp_verified=True,
                )
            )  # fmt: skip
            await s.commit()
        return user


async def add_jobs(*jobs: Job) -> None:
    async with SessionLocal() as s:
        for i, job in enumerate(jobs):
            job.external_id, job.canonical_key = f"x{i}-{job.role}", f"k{i}-{job.role}"
            job.posted_at = datetime.now(UTC)
            s.add(job)
        await s.commit()


def email_job(**kw: object) -> Job:
    return make_job(**{"apply_url": "mailto:hr@acme.example", "apply_kind": "email", **kw})


async def match_ids(user: User) -> dict[str, str]:
    async with SessionLocal() as s:
        db_user = await s.get(User, user.id)
        assert db_user is not None
        await run_matching(s, db_user, None)
        rows = (await s.execute(select(Match.id, Job.role).join(Job, Job.id == Match.job_id))).all()
        return {role: str(mid) for mid, role in rows}


async def dispatch(now: datetime | None = None) -> dict[str, int]:
    async with SessionLocal() as s:
        return await dispatch_due(s, now or datetime.now(UTC) + timedelta(hours=1))


def sent_to(outbox: MemoryTransport, address: str) -> list[EmailMessage]:
    return [m for m in outbox.outbox if m["To"] == address]


async def test_email_application_end_to_end(
    user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    user = await setup(user_client)
    await add_jobs(email_job(role="Backend Developer Intern"))
    mid = (await match_ids(user))["Backend Developer Intern"]

    app = (await user_client.post("/api/applications", json={"match_id": mid})).json()
    assert app["status"] == "ready" and app["channel"] == "email"
    assert app["to_address"] == "hr@acme.example"
    assert app["subject"] == "Application for Backend Developer Intern – Asha Verma"
    assert app["body"].startswith("Dear Acme Labs hiring team")
    # Nothing is sent until the student approves.
    assert not sent_to(outbox, "hr@acme.example")
    again = await user_client.post("/api/applications", json={"match_id": mid})
    assert again.status_code == 409

    edited = "Dear Acme team,\n\nPlease find my resume attached.\n\nAsha"
    queued = (
        await user_client.post(f"/api/applications/{app['id']}/send", json={"body": edited})
    ).json()
    assert queued["status"] == "queued"
    assert await dispatch() == {"sent": 1}

    [msg] = sent_to(outbox, "hr@acme.example")
    assert msg["From"] == "Asha Verma <asha@gmail.com>" and msg["Reply-To"] == STUDENT_MAIL
    assert msg.get_body(preferencelist=("plain",)).get_content().strip() == edited  # type: ignore[union-attr]
    [attachment] = list(msg.iter_attachments())
    assert attachment.get_filename() == "Asha_Verma_Resume.pdf"
    assert attachment.get_content().startswith(b"%PDF")

    detail = (await user_client.get(f"/api/applications/{app['id']}")).json()
    assert detail["status"] == "submitted" and detail["submitted_at"]
    assert [e["to_status"] for e in detail["events"]] == [
        "preparing",
        "ready",
        "queued",
        "submitting",
        "submitted",
    ]

    # Running the dispatcher again never re-sends.
    assert await dispatch() == {}
    assert len(sent_to(outbox, "hr@acme.example")) == 1
    matches = (
        await user_client.get("/api/matches", params={"decision": "all", "min_score": 0})
    ).json()
    assert matches["items"][0]["application_status"] == "submitted"


async def test_same_job_on_another_site_counts_as_applied(user_client: AsyncClient) -> None:
    user = await setup(user_client)
    await add_jobs(email_job(role="Backend Developer Intern"))
    mid = (await match_ids(user))["Backend Developer Intern"]
    await user_client.post("/api/applications", json={"match_id": mid})
    async with SessionLocal() as s:
        root = await s.scalar(select(Job))
        assert root is not None
        copy = make_job(role="Backend Developer Intern", source="careerlift", external_id="copy",
                        canonical_key="copy", duplicate_of=root.id)  # fmt: skip
        s.add(copy)
        await s.commit()
        assert await existing_application(s, user.id, copy) is not None


async def test_crash_mid_send_is_never_resent(
    user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    user = await setup(user_client)
    await add_jobs(email_job(role="Backend Developer Intern"))
    mid = (await match_ids(user))["Backend Developer Intern"]
    app = (await user_client.post("/api/applications", json={"match_id": mid})).json()
    await user_client.post(f"/api/applications/{app['id']}/send", json={})
    async with SessionLocal() as s:  # simulate a crash after "submitting" was saved
        await s.execute(
            update(Application).values(
                status="submitting", updated_at=datetime.now(UTC) - timedelta(minutes=30)
            )
        )
        await s.commit()
    await dispatch()
    detail = (await user_client.get(f"/api/applications/{app['id']}")).json()
    assert detail["status"] == "needs_action" and "Sent folder" in detail["action_reason"]
    assert not sent_to(outbox, "hr@acme.example")


class FailingTransport:
    def __init__(self, exc: Exception) -> None:
        self.exc = exc
        self.calls = 0

    async def send(self, config: SMTPConfig, message: EmailMessage) -> None:
        self.calls += 1
        if config.username == STUDENT_MAIL:
            raise self.exc


async def _queued_app(client: AsyncClient) -> str:
    user = await setup(client)
    await add_jobs(email_job(role="Backend Developer Intern"))
    mid = (await match_ids(user))["Backend Developer Intern"]
    app = (await client.post("/api/applications", json={"match_id": mid})).json()
    await client.post(f"/api/applications/{app['id']}/send", json={})
    return str(app["id"])


async def test_rejected_password_pauses_email(user_client: AsyncClient) -> None:
    app_id = await _queued_app(user_client)
    transport = FailingTransport(aiosmtplib.SMTPAuthenticationError(535, "bad credentials"))
    mail.set_transport(transport)
    assert await dispatch() == {"auth": 1}
    detail = (await user_client.get(f"/api/applications/{app_id}")).json()
    assert detail["status"] == "needs_action" and "Settings" in detail["action_reason"]
    assert (await user_client.get("/api/settings")).json()["smtp_verified"] is False
    assert transport.calls == 2  # the application, then the alert to the student (system mailer)


async def test_transient_errors_retry_then_fail(user_client: AsyncClient) -> None:
    app_id = await _queued_app(user_client)
    mail.set_transport(FailingTransport(OSError("Connection reset")))
    now = datetime.now(UTC)
    for i in range(3):
        await dispatch(now + timedelta(hours=2 * (i + 1)))
    detail = (await user_client.get(f"/api/applications/{app_id}")).json()
    assert detail["status"] == "failed" and "connect" in detail["error"].lower()
    assert [e["to_status"] for e in detail["events"]].count("submitting") == 3


async def test_caps_cooldown_and_spacing(user_client: AsyncClient, outbox: MemoryTransport) -> None:
    user = await setup(user_client, prefs={"daily_cap": 1, "per_source_daily_cap": 1,
                                           "company_cooldown_days": 30})  # fmt: skip
    await add_jobs(
        email_job(role="Backend Developer Intern"),
        email_job(role="Backend Platform Intern", company="Acme Labs"),
        email_job(
            role="Backend API Intern", company="Other Co", apply_url="mailto:jobs@other.example"
        ),
    )
    ids = await match_ids(user)
    a = (
        await user_client.post(
            "/api/applications", json={"match_id": ids["Backend Developer Intern"]}
        )
    ).json()
    b = (
        await user_client.post(
            "/api/applications", json={"match_id": ids["Backend Platform Intern"]}
        )
    ).json()
    c = (
        await user_client.post("/api/applications", json={"match_id": ids["Backend API Intern"]})
    ).json()
    await user_client.post(f"/api/applications/{a['id']}/send", json={})

    # Same company within the cooldown: blocked unless the student overrides it.
    resp = await user_client.post(f"/api/applications/{b['id']}/send", json={})
    assert resp.status_code == 409 and "30 days" in resp.json()["detail"]

    q = (await user_client.post(f"/api/applications/{c['id']}/send", json={})).json()
    async with SessionLocal() as s:
        first = await s.get(Application, a["id"])
        second = await s.get(Application, q["id"])
        assert first and second and first.scheduled_at and second.scheduled_at
        assert second.scheduled_at - first.scheduled_at >= timedelta(seconds=75)

    await dispatch()  # one per student per run, and the daily cap is 1
    await dispatch(datetime.now(UTC) + timedelta(hours=2))
    assert len(sent_to(outbox, "hr@acme.example")) == 1
    assert not sent_to(outbox, "jobs@other.example")
    assert (await user_client.get(f"/api/applications/{c['id']}")).json()["status"] == "queued"


async def test_send_requires_working_email(user_client: AsyncClient) -> None:
    user = await setup(user_client, smtp=False)
    await add_jobs(email_job(role="Backend Developer Intern"))
    mid = (await match_ids(user))["Backend Developer Intern"]
    app = (await user_client.post("/api/applications", json={"match_id": mid})).json()
    assert any("Settings" in w for w in app["warnings"])
    resp = await user_client.post(f"/api/applications/{app['id']}/send", json={})
    assert resp.status_code == 409


async def test_closed_job_is_skipped_at_send_time(
    user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    app_id = await _queued_app(user_client)
    async with SessionLocal() as s:
        await s.execute(update(Job).values(status="closed"))
        await s.commit()
    await dispatch()
    assert (await user_client.get(f"/api/applications/{app_id}")).json()["status"] == "skipped"
    assert not sent_to(outbox, "hr@acme.example")


async def test_handoff_and_email_links(user_client: AsyncClient, outbox: MemoryTransport) -> None:
    user = await setup(user_client)
    await add_jobs(make_job(role="Backend Developer Intern", apply_kind="external",
                            apply_url="https://acme.example/careers/1"))  # fmt: skip
    mid = (await match_ids(user))["Backend Developer Intern"]
    app = (await user_client.post("/api/applications", json={"match_id": mid})).json()
    assert app["status"] == "needs_action" and app["channel"] == "handoff"

    me = (await user_client.get("/api/auth/me")).json()
    [msg] = sent_to(outbox, me["email"])[-1:]
    assert msg["Subject"] == "Ready to apply: Backend Developer Intern at Acme Labs"
    text = msg.get_body(preferencelist=("plain",)).get_content()  # type: ignore[union-attr]
    assert "https://acme.example/careers/1" in text and "Dear Acme Labs" in text
    assert [a.get_filename() for a in msg.iter_attachments()] == ["Asha_Verma_Resume.pdf"]
    applied_token = text.split("I applied:")[1].split("token=")[1].split()[0]

    # The link works without logging in, but only after confirming.
    anon = AsyncClient(transport=user_client._transport, base_url="http://test",  # type: ignore[attr-defined]
                       headers={"Origin": "http://localhost:3000"})  # fmt: skip
    preview = (await anon.post("/api/actions/preview", json={"token": applied_token})).json()
    assert preview == {"action": "applied", "role": "Backend Developer Intern",
                       "company": "Acme Labs", "status": "needs_action"}  # fmt: skip
    assert (await user_client.get(f"/api/applications/{app['id']}")).json()[
        "status"
    ] == "needs_action"
    done = await anon.post("/api/actions/confirm", json={"token": applied_token})
    assert done.status_code == 200 and "marked as applied" in done.json()["message"]
    assert (
        (await anon.post("/api/actions/confirm", json={"token": applied_token}))
        .json()["message"]
        .startswith("Already")
    )
    assert (await anon.post("/api/actions/confirm", json={"token": "nonsense"})).status_code == 400

    # Withdraw, and invalid moves are refused.
    resp = await user_client.post(
        f"/api/applications/{app['id']}/mark", json={"action": "withdraw"}
    )
    assert resp.json()["status"] == "withdrawn"
    resp = await user_client.post(f"/api/applications/{app['id']}/mark", json={"action": "reopen"})
    assert resp.status_code == 409
    page = (await user_client.get("/api/applications", params={"group": "closed"})).json()
    assert page["counts"]["closed"] == 1 and page["items"][0]["status"] == "withdrawn"


async def test_auto_mode(user_client: AsyncClient, outbox: MemoryTransport, enqueued: list) -> None:
    user = await setup(user_client, prefs={"mode": "auto_high_confidence", "auto_submit_score": 85})
    await add_jobs(
        email_job(role="Backend Developer Intern"),
        make_job(role="Backend Platform Intern", company="Lever Co", apply_kind="ats_form",
                 apply_url="https://jobs.lever.co/x/1"),
        email_job(role="Backend API Intern", company="Weak Co", apply_url="mailto:a@weak.example"),
    )  # fmt: skip
    await match_ids(user)
    async with SessionLocal() as s:  # pretend the AI scored them
        await s.execute(update(Match).values(method="llm:fake", score=90))
        await s.execute(
            update(Match)
            .where(Match.job_id.in_(select(Job.id).where(Job.company == "Weak Co")))
            .values(score=70)
        )
        await s.commit()
        db_user = await s.get(User, user.id)
        assert db_user is not None
        assert await auto_apply(s, db_user) == 2
    page = (await user_client.get("/api/applications")).json()
    by_role = {a["job"]["role"]: a for a in page["items"]}
    assert (
        by_role["Backend Developer Intern"]["status"] == "queued"
        and by_role["Backend Developer Intern"]["auto"]
    )
    form_app = by_role["Backend Platform Intern"]
    assert form_app["status"] == "preparing" and form_app["channel"] == "form"
    assert ("analyze_application", (form_app["id"],)) in enqueued
    assert "Backend API Intern" not in by_role  # below the auto-apply score
    await dispatch()
    assert len(sent_to(outbox, "hr@acme.example")) == 1


async def test_review_mode_never_sends_by_itself(
    user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    user = await setup(user_client)  # mode defaults to review
    await add_jobs(email_job(role="Backend Developer Intern"))
    await match_ids(user)
    async with SessionLocal() as s:
        await s.execute(update(Match).values(method="llm:fake", score=99))
        await s.commit()
        db_user = await s.get(User, user.id)
        assert db_user is not None
        assert await auto_apply(s, db_user) == 0
    await dispatch()
    assert not sent_to(outbox, "hr@acme.example")


async def test_daily_digest(user_client: AsyncClient, outbox: MemoryTransport) -> None:
    user = await setup(user_client)
    await add_jobs(make_job(role="Backend Developer Intern", apply_kind="external",
                            apply_url="https://acme.example/careers/1"))  # fmt: skip
    mid = (await match_ids(user))["Backend Developer Intern"]
    await user_client.post("/api/applications", json={"match_id": mid})
    async with SessionLocal() as s:
        settings = await s.get(UserSettings, user.id)
        assert settings is not None
        ist_7am = datetime(2026, 11, 4, 1, 30, tzinfo=UTC)  # 07:00 in Asia/Kolkata
        assert not is_due(settings, ist_7am)
        assert is_due(settings, ist_7am + timedelta(hours=1))
        db_user = await s.get(User, user.id)
        assert db_user is not None
        assert await build_and_send(s, db_user, datetime.now(UTC))
        settings = await s.get(UserSettings, user.id)
        assert settings is not None and not is_due(settings, datetime.now(UTC))
    digest = outbox.outbox[-1]
    assert digest["Subject"].startswith("FindIntern: 1 waiting for you")
    body = digest.get_body(preferencelist=("plain",)).get_content()  # type: ignore[union-attr]
    assert "Backend Developer Intern at Acme Labs" in body
    # They applied on the company's site: one tap in the email records it.
    token = re.search(r"I applied: \S+/action\?token=(\S+)", body).group(1)  # type: ignore[union-attr]
    r = await user_client.post("/api/actions/confirm", json={"token": token})
    assert r.status_code == 200, r.text
    apps = (await user_client.get("/api/applications")).json()["items"]
    assert [a["status"] for a in apps] == ["submitted"]


async def test_digest_can_be_turned_off(user_client: AsyncClient) -> None:
    await setup(user_client)
    out = (await user_client.put("/api/settings", json={"digest_enabled": False})).json()
    assert out["digest_enabled"] is False
    async with SessionLocal() as s:
        settings = await s.scalar(select(UserSettings))
        assert settings is not None and not is_due(settings, datetime.now(UTC) + timedelta(days=1))


async def test_apply_answers_before_the_draft_is_written(
    user_client: AsyncClient, outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Tailoring takes an LLM call and a PDF: the tap answers first, the worker writes it."""
    import app.api.applications
    from app.workers.main import prepare_application

    queued: list[tuple[str, tuple[object, ...]]] = []

    async def record(function: str, *args: object) -> None:
        queued.append((function, args))

    monkeypatch.setattr(app.api.applications, "enqueue", record)
    user = await setup(user_client)
    await add_jobs(
        email_job(role="Backend Developer Intern"),
        make_job(role="Python Developer Intern", apply_kind="external",
                 apply_url="https://acme.example/careers/2"),
    )  # fmt: skip
    ids = await match_ids(user)
    me = (await user_client.get("/api/auth/me")).json()
    before = len(sent_to(outbox, me["email"]))
    email_app = (
        await user_client.post(
            "/api/applications", json={"match_id": ids["Backend Developer Intern"]}
        )
    ).json()
    handoff = (
        await user_client.post(
            "/api/applications", json={"match_id": ids["Python Developer Intern"]}
        )
    ).json()
    assert (email_app["status"], email_app["body"]) == ("preparing", "")
    assert (handoff["status"], handoff["body"]) == ("needs_action", "")
    assert handoff["action_reason"].startswith("Apply on ")
    assert len(sent_to(outbox, me["email"])) == before  # "ready to apply" waits for the draft

    assert [f for f, _ in queued] == ["prepare_application", "prepare_application"]
    for _, args in queued:
        await prepare_application({}, *args)
    email_app = (await user_client.get(f"/api/applications/{email_app['id']}")).json()
    handoff = (await user_client.get(f"/api/applications/{handoff['id']}")).json()
    assert email_app["status"] == "ready" and email_app["body"].startswith("Dear Acme Labs")
    assert handoff["status"] == "needs_action" and handoff["body"].startswith("Dear Acme Labs")
    [ready] = sent_to(outbox, me["email"])[before:]
    assert ready["Subject"] == "Ready to apply: Python Developer Intern at Acme Labs"


async def test_a_failed_draft_leaves_the_email_to_the_student(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.services.applying.service as service

    async def broken(*args: object) -> None:
        raise RuntimeError("LLM down")

    monkeypatch.setattr(service, "_fill", broken)
    user = await setup(user_client)
    await add_jobs(email_job(role="Backend Developer Intern"))
    mid = (await match_ids(user))["Backend Developer Intern"]
    app = (await user_client.post("/api/applications", json={"match_id": mid})).json()
    assert app["status"] == "needs_action" and "couldn't draft" in app["action_reason"]


async def test_a_handoff_needs_no_confirmed_facts(user_client: AsyncClient) -> None:
    """The student submits a hand-off themselves, so it opens at once. Email applications, sent
    in their name, still need confirmed facts."""
    user = await setup(user_client)
    await add_jobs(
        email_job(role="Backend Developer Intern"),
        make_job(role="Python Developer Intern", apply_kind="portal", source="internshala",
                 apply_url="https://internshala.com/internship/detail/x"),
    )  # fmt: skip
    ids = await match_ids(user)
    async with SessionLocal() as s:
        await s.execute(update(Profile).values(facts_confirmed_at=None))
        await s.commit()
    email = await user_client.post(
        "/api/applications", json={"match_id": ids["Backend Developer Intern"]}
    )
    assert email.status_code == 400 and "facts" in email.json()["detail"]
    handoff = (
        await user_client.post(
            "/api/applications", json={"match_id": ids["Python Developer Intern"]}
        )
    ).json()
    assert handoff["status"] == "needs_action" and handoff["channel"] == "handoff"
    assert handoff["action_reason"].startswith("Apply on Internshala:")
    # The student pastes the letter themselves, so it's written from the resume's facts anyway.
    assert handoff["body"].startswith("Dear Acme Labs") and handoff["error"] == ""
