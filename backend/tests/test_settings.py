from email.message import EmailMessage

import aiosmtplib
from httpx import AsyncClient
from sqlalchemy import select

from app.db import SessionLocal
from app.models import EmailLog, UserSettings
from app.services import mail
from app.services.mail import MemoryTransport, SMTPConfig

SMTP = {
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "smtp_username": "asha@gmail.com",
    "smtp_password": "abcd efgh ijkl mnop",
    "smtp_starttls": True,
    "smtp_from_name": "Asha",
}


async def test_secrets_are_encrypted_and_masked(user_client: AsyncClient) -> None:
    out = (await user_client.put("/api/settings", json={**SMTP, "llm_api_key": "sk-secret"})).json()
    assert out["smtp_password_set"] and out["llm_key_set"]
    assert "smtp_password" not in out and "llm_api_key" not in out
    async with SessionLocal() as s:
        row = await s.scalar(select(UserSettings))
        assert row is not None
        assert "abcd" not in row.smtp_password_enc and "sk-secret" not in row.llm_api_key_enc
    # Omitted secrets are left alone; "" clears.
    out = (await user_client.put("/api/settings", json={"smtp_from_name": "A V"})).json()
    assert out["smtp_password_set"]
    out = (await user_client.put("/api/settings", json={"llm_api_key": ""})).json()
    assert not out["llm_key_set"]


async def test_smtp_test_success(user_client: AsyncClient, outbox: MemoryTransport) -> None:
    await user_client.put("/api/settings", json=SMTP)
    resp = await user_client.post("/api/settings/smtp/test")
    assert resp.status_code == 200
    msg = outbox.outbox[-1]
    assert msg["To"] == "asha@gmail.com" and msg["From"] == "Asha <asha@gmail.com>"
    out = (await user_client.get("/api/settings")).json()
    assert out["smtp_verified"] is True
    assert (await user_client.get("/api/auth/me")).json()["onboarding"]["email"] is True
    # Changing the server invalidates the verification.
    out = (await user_client.put("/api/settings", json={"smtp_port": 465})).json()
    assert out["smtp_verified"] is False


class FailingTransport:
    async def send(self, config: SMTPConfig, message: EmailMessage) -> None:
        raise aiosmtplib.SMTPAuthenticationError(535, "Username and Password not accepted")


async def test_smtp_test_failure_is_logged(user_client: AsyncClient) -> None:
    await user_client.put("/api/settings", json=SMTP)
    mail.set_transport(FailingTransport())
    resp = await user_client.post("/api/settings/smtp/test")
    assert resp.status_code == 400
    assert "rejected" in resp.json()["detail"] and "App Password" in resp.json()["detail"]
    async with SessionLocal() as s:
        entry = await s.scalar(select(EmailLog).where(EmailLog.kind == "smtp_test"))
        assert entry is not None and entry.status == "failed" and "535" in entry.error
    assert (await user_client.get("/api/settings")).json()["smtp_verified"] is False


async def test_smtp_test_requires_settings(user_client: AsyncClient) -> None:
    assert (await user_client.post("/api/settings/smtp/test")).status_code == 400


async def test_llm_test_without_key(user_client: AsyncClient) -> None:
    resp = await user_client.post("/api/settings/llm/test")
    assert resp.status_code == 400


class NoAuthTransport:
    async def send(self, config: SMTPConfig, message: EmailMessage) -> None:
        raise aiosmtplib.SMTPException("The SMTP AUTH extension is not supported by this server.")


class UnreachableTransport:
    async def send(self, config: SMTPConfig, message: EmailMessage) -> None:
        raise OSError("Connection refused")


async def test_smtp_errors_are_explained(user_client: AsyncClient) -> None:
    await user_client.put("/api/settings", json=SMTP)
    mail.set_transport(NoAuthTransport())
    detail = (await user_client.post("/api/settings/smtp/test")).json()["detail"]
    assert "STARTTLS" in detail
    mail.set_transport(UnreachableTransport())
    detail = (await user_client.post("/api/settings/smtp/test")).json()["detail"]
    assert "smtp.gmail.com:587" in detail
