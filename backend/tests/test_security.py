import json
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy import select, update

from app.config import Settings, get_settings
from app.db import SessionLocal
from app.models import Application, Job, Match, SavedAnswer, User
from app.netguard import TargetRefused, check_personal_smtp, is_private_literal
from app.services.applying.auto import auto_apply
from app.services.applying.dispatch import dispatch_due
from app.services.harvest import run_source
from app.services.mail import MemoryTransport
from app.services.mail.sender import OutgoingEmail, SMTPConfig, build_message
from app.sources import base, fetch
from app.sources.normalize import safe_url
from tests.conftest import signup_verified
from tests.matching_helpers import make_job
from tests.sources_helpers import make_fetcher
from tests.test_applications import add_jobs, email_job, match_ids, setup

GOOD_KEY = "3kE2t9YqXq9m2v1yqVZ0n4bq2o6Yb7o0m8J9rQ0n5sE="


def prod(**kw: object) -> Settings:
    defaults = {"env": "prod", "secret_key": "x" * 40, "encryption_key": GOOD_KEY,
                "app_url": "https://findintern.example",
                "database_url": "postgresql+psycopg://findintern:s3cret@postgres/findintern"}  # fmt: skip
    return Settings(_env_file=None, **{**defaults, **kw})  # type: ignore[arg-type,call-arg]


def test_production_refuses_unsafe_settings() -> None:
    assert prod().env == "prod"
    for bad in ({"secret_key": "change-me"}, {"secret_key": "short"},
                {"encryption_key": "change-me"}, {"encryption_key": ""},
                {"app_url": "http://findintern.example"},
                {"database_url": "postgresql+psycopg://findintern:findintern@postgres/findintern"}):  # fmt: skip
        with pytest.raises(ValidationError):
            prod(**bad)


@pytest.mark.parametrize(
    "host", ["localhost", "127.0.0.1", "10.0.0.5", "169.254.169.254", "192.168.1.1", "[::1]",
             "100.64.0.1", "db.internal", "mailpit.local"],
)  # fmt: skip
def test_private_targets(host: str) -> None:
    assert is_private_literal(host)


def test_public_targets() -> None:
    assert not is_private_literal("smtp.gmail.com") and not is_private_literal("8.8.8.8")


async def test_student_smtp_cannot_reach_internal_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "allow_private_smtp", False)
    refused = [("169.254.169.254", 587, True), ("postgres", 587, True),
               ("smtp.gmail.com", 5432, True), ("smtp.gmail.com", 587, False)]  # fmt: skip
    for host, port, tls in refused:
        with pytest.raises(TargetRefused):
            await check_personal_smtp(host, port, tls=tls)


async def test_smtp_test_endpoint_refuses_internal_host(
    user_client: AsyncClient, outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "allow_private_smtp", False)
    await user_client.put("/api/settings", json={
        "smtp_host": "169.254.169.254", "smtp_port": 587, "smtp_username": "a@example.com",
        "smtp_password": "x", "smtp_starttls": True})  # fmt: skip
    before = len(outbox.outbox)
    resp = await user_client.post("/api/settings/smtp/test")
    assert resp.status_code == 400 and "public mail server" in resp.json()["detail"]
    assert len(outbox.outbox) == before


def test_headers_cannot_be_injected() -> None:
    msg = build_message(
        SMTPConfig(host="x", port=587, from_address="a@example.com"),
        OutgoingEmail(to="b@example.com", subject="Hi\r\nBcc: victim@example.com", text="body"),
    )
    assert msg["Bcc"] is None and msg["Subject"] == "Hi Bcc: victim@example.com"


def test_only_safe_link_schemes() -> None:
    assert safe_url("https://a.example/j") and safe_url("mailto:a@b.co", allow_mailto=True)
    for bad in (
        "javascript:alert(1)",
        " JaVaScRiPt:alert(1)",
        "data:text/html,x",
        "file:///etc/passwd",
    ):
        assert safe_url(bad, allow_mailto=True) == ""
    assert safe_url("mailto:a@b.co") == ""


async def test_harvest_drops_script_links() -> None:
    source = base.RawJob(external_id="x", url="javascript:alert(1)", company="Evil", role="Intern")
    good = base.RawJob(external_id="y", url="https://a.example/j", company="Good", role="Intern",
                       apply_url="javascript:alert(1)")  # fmt: skip

    class Fake(base.Source):
        name, display_name, homepage = "internshala", "Fake", "https://a.example"

        async def discover(self, ctx):  # type: ignore[no-untyped-def,override]
            yield source
            yield good

    from app.services import harvest as module

    original = module.SOURCES["internshala"]
    module.SOURCES["internshala"] = Fake()
    try:
        async with SessionLocal() as s, make_fetcher() as f:
            await run_source(s, "internshala", fetcher=f)
    finally:
        module.SOURCES["internshala"] = original
    async with SessionLocal() as s:
        [job] = list(await s.scalars(select(Job)))
    assert job.company == "Good" and job.apply_url == "https://a.example/j"


async def test_fetcher_refuses_redirect_to_private_address() -> None:
    import httpx

    def route(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "http://169.254.169.254/meta"})

    async with make_fetcher(route) as f:
        with pytest.raises(fetch.BlockedError):
            await f.get_json("https://a.example/jobs")


async def test_cross_origin_writes_only_allowed_for_token_routes(client: AsyncClient) -> None:
    headers = {"Origin": "https://evil.example", "Authorization": "Bearer fi_x"}
    assert (await client.post("/api/auth/logout", headers=headers)).status_code == 403
    assert (
        await client.post("/api/extension/applications/x/submitted", headers=headers)
    ).status_code != 403


async def test_request_id_is_sanitized(client: AsyncClient) -> None:
    resp = await client.get("/api/health", headers={"X-Request-ID": 'a"b<script>'})
    assert "<" not in resp.headers["x-request-id"]


async def test_admin_email_decides_admin(
    client: AsyncClient, outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "admin_email", "boss@example.com")
    await signup_verified(client, outbox, "first@example.com")
    assert (await client.get("/api/auth/me")).json()["is_admin"] is False
    await client.post("/api/auth/logout")
    await signup_verified(client, outbox, "boss@example.com")
    assert (await client.get("/api/auth/me")).json()["is_admin"] is True


async def test_auto_mode_never_emails_personal_addresses_unreviewed(
    user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    user = await setup(user_client, prefs={"mode": "auto_high_confidence", "auto_submit_score": 85})
    await add_jobs(email_job(role="Backend Developer Intern", apply_url="mailto:hr.jobs@gmail.com",
                             flags=["free_email_recruiter"]))  # fmt: skip
    await match_ids(user)
    async with SessionLocal() as s:
        await s.execute(update(Match).values(method="llm:fake", score=95))
        await s.commit()
        db_user = await s.get(User, user.id)
        assert db_user is not None
        assert await auto_apply(s, db_user) == 1
        await dispatch_due(s, datetime.now(UTC) + timedelta(hours=1))
        app = await s.scalar(select(Application))
        assert app is not None and app.status == "ready"
    assert not [m for m in outbox.outbox if m["To"] == "hr.jobs@gmail.com"]


async def test_stuck_form_recovers(
    user_client: AsyncClient, enqueued: list[tuple[str, tuple[object, ...]]]
) -> None:
    user = await setup(user_client)
    await add_jobs(make_job(role="Backend Developer Intern", apply_kind="ats_form",
                            apply_url="https://jobs.lever.co/acme/1/apply"))  # fmt: skip
    mid = (await match_ids(user))["Backend Developer Intern"]
    app = (await user_client.post("/api/applications", json={"match_id": mid})).json()
    assert app["status"] == "preparing"
    async with SessionLocal() as s:
        # Still waiting for the heavy slot (a harvest can hold it for 20+ minutes): left alone.
        await s.execute(
            update(Application).values(updated_at=datetime.now(UTC) - timedelta(minutes=25))
        )
        await s.commit()
        await dispatch_due(s)
    assert (await user_client.get(f"/api/applications/{app['id']}")).json()["status"] == "preparing"
    # A worker restart lost the read: FindIntern tries again on its own, twice.
    for _ in range(2):
        enqueued.clear()
        async with SessionLocal() as s:
            await s.execute(
                update(Application).values(updated_at=datetime.now(UTC) - timedelta(hours=1))
            )
            await s.commit()
            await dispatch_due(s)
        detail = (await user_client.get(f"/api/applications/{app['id']}")).json()
        assert detail["status"] == "preparing"
        assert enqueued == [("analyze_application", (app["id"],))]
    # Still stuck after that: now the student is asked.
    async with SessionLocal() as s:
        await s.execute(
            update(Application).values(updated_at=datetime.now(UTC) - timedelta(hours=1))
        )
        await s.commit()
        await dispatch_due(s)
    detail = (await user_client.get(f"/api/applications/{app['id']}")).json()
    assert detail["status"] == "needs_action" and "reading" in detail["action_reason"]


async def test_export_is_complete_and_has_no_secrets(user_client: AsyncClient) -> None:
    user = await setup(user_client)
    await add_jobs(email_job(role="Backend Developer Intern"))
    mid = (await match_ids(user))["Backend Developer Intern"]
    await user_client.post("/api/applications", json={"match_id": mid})
    await user_client.post("/api/tokens", json={"name": "t"})
    async with SessionLocal() as s:
        s.add(SavedAnswer(user_id=user.id, question_key="q", question="Q?", answer="A"))
        await s.commit()
    data = (await user_client.get("/api/account/export")).json()
    assert data["applications"][0]["company"] == "Acme Labs"
    assert data["matches"] and data["saved_answers"] == [{"question": "Q?", "answer": "A"}]
    text = json.dumps(data)
    assert "app-password" not in text and "password_hash" not in text and "token_hash" not in text


def test_worker_can_rerun_finished_jobs() -> None:
    from app.workers.main import WorkerSettings

    assert WorkerSettings.keep_result == 0
