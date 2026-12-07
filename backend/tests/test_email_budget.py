"""The server's daily email allowance: routine mail pauses before sign-up codes are at risk."""

import aiosmtplib
import pytest
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import EmailLog
from app.services.mail import MemoryTransport, OutgoingEmail, send_email, set_transport


def _mail(to: str = "student@example.com") -> OutgoingEmail:
    return OutgoingEmail(to=to, subject="Hello", text="Hi")


async def test_routine_mail_pauses_but_codes_still_go(
    outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SYSTEM_EMAIL_DAILY_LIMIT", "5")  # routine mail stops at 4
    get_settings.cache_clear()
    try:
        async with SessionLocal() as s:
            for _ in range(3):
                assert await send_email(s, _mail(), kind="alert")
            # Students' own outreach goes through their mailbox and isn't counted.
            assert await send_email(s, _mail(), kind="outreach")
            assert await send_email(s, _mail(), kind="otp_verify")
            await s.commit()
            assert not await send_email(s, _mail(), kind="digest")  # 4 of 5 used: paused
            assert await send_email(s, _mail(), kind="otp_verify")  # codes still go out
            await s.commit()
            rows = list(await s.scalars(select(EmailLog.kind).where(EmailLog.status == "skipped")))
        assert rows == ["digest"]
        assert len(outbox.outbox) == 6
    finally:
        get_settings.cache_clear()


async def test_no_limit_by_default(outbox: MemoryTransport) -> None:
    async with SessionLocal() as s:
        for _ in range(10):
            assert await send_email(s, _mail(), kind="alert")
        await s.commit()
    assert len(outbox.outbox) == 10


class FlakyTransport:
    """Refuses everything sent through `down` hosts, records the rest."""

    def __init__(self, down: set[str]) -> None:
        self.down = down
        self.sent: list[tuple[str, str]] = []

    async def send(self, config, message) -> None:  # type: ignore[no-untyped-def]
        if config.host in self.down:
            raise aiosmtplib.SMTPDataError(554, "daily sending limit reached")
        self.sent.append((config.host, str(message["From"])))


def _with_fallback(monkeypatch: pytest.MonkeyPatch, **extra: str) -> None:
    for key, value in {
        "SMTP_HOST": "smtp-relay.brevo.com",
        "SMTP_FROM": "FindIntern <no-reply@findintern.tech>",
        "SMTP_FALLBACK_HOST": "smtp.resend.com",
        **extra,
    }.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()


async def test_fallback_account_sends_when_the_main_one_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _with_fallback(monkeypatch)
    transport = FlakyTransport(down={"smtp-relay.brevo.com"})
    set_transport(transport)
    try:
        async with SessionLocal() as s:
            assert await send_email(s, _mail(), kind="otp_verify")
            await s.commit()
            log = await s.scalar(select(EmailLog))
        assert transport.sent == [("smtp.resend.com", "FindIntern <no-reply@findintern.tech>")]
        assert log is not None and log.status == "sent"
        assert log.error.startswith("sent via smtp.resend.com after: smtp-relay.brevo.com")

        transport.down.add("smtp.resend.com")  # both down: one failed row, nothing sent
        async with SessionLocal() as s:
            assert not await send_email(s, _mail(), kind="otp_verify")
            await s.commit()
            failed = await s.scalar(select(EmailLog).where(EmailLog.status == "failed"))
        assert failed is not None and "smtp.resend.com" in failed.error
    finally:
        get_settings.cache_clear()


async def test_fallback_goes_first_once_the_main_allowance_is_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _with_fallback(
        monkeypatch, SYSTEM_EMAIL_DAILY_LIMIT="2", SYSTEM_EMAIL_FALLBACK_DAILY_LIMIT="100"
    )
    transport = FlakyTransport(down=set())
    set_transport(transport)
    try:
        async with SessionLocal() as s:
            for _ in range(4):
                assert await send_email(s, _mail(), kind="alert")  # 102 together: not paused
                await s.commit()
        assert [host for host, _ in transport.sent] == [
            "smtp-relay.brevo.com", "smtp-relay.brevo.com", "smtp.resend.com", "smtp.resend.com",
        ]  # fmt: skip
    finally:
        get_settings.cache_clear()
