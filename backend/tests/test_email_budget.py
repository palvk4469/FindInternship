"""The server's daily email allowance: routine mail pauses before sign-up codes are at risk."""

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import EmailLog
from app.services.mail import MemoryTransport, OutgoingEmail, send_email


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
