"""Outgoing email.

Two kinds of sender share this module:
- the *system* mailer (OTP codes, alerts, digests), configured from `SMTP_*` env vars;
- a *personal* mailer per user (applications), configured in the user's settings.

Every send is recorded in `email_log`. Tests swap the transport for `MemoryTransport`.
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr, make_msgid, parseaddr
from pathlib import Path
from typing import Any, Protocol

import aiosmtplib
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import EmailLog, UserSettings
from app.security import decrypt_secret

log = logging.getLogger(__name__)

_templates = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


@dataclass(frozen=True)
class SMTPConfig:
    host: str
    port: int
    username: str = ""
    password: str = ""
    starttls: bool = False
    from_address: str = ""

    @property
    def use_tls(self) -> bool:
        # Port 465 is implicit TLS; 587/25 upgrade with STARTTLS.
        return self.port == 465


@dataclass
class Attachment:
    filename: str
    content: bytes
    mime: str = "application/pdf"


@dataclass
class OutgoingEmail:
    to: str
    subject: str
    text: str
    html: str | None = None
    reply_to: str | None = None
    attachments: list[Attachment] = field(default_factory=list)
    message_id: str = ""  # set by send_email
    # Replies and follow-ups: the Message-ID answered, and the thread's earlier Message-IDs.
    in_reply_to: str = ""
    references: list[str] = field(default_factory=list)


class Transport(Protocol):
    async def send(self, config: SMTPConfig, message: EmailMessage) -> None: ...


class SMTPTransport:
    async def send(self, config: SMTPConfig, message: EmailMessage) -> None:
        await aiosmtplib.send(
            message,
            hostname=config.host,
            port=config.port,
            username=config.username or None,
            password=config.password or None,
            start_tls=config.starttls and not config.use_tls,
            use_tls=config.use_tls,
            timeout=30,
        )


class MemoryTransport:
    """Collects messages instead of sending them (tests, dry runs)."""

    def __init__(self) -> None:
        self.outbox: list[EmailMessage] = []

    async def send(self, config: SMTPConfig, message: EmailMessage) -> None:
        self.outbox.append(message)


_transport: Transport = SMTPTransport()


def get_transport() -> Transport:
    return _transport


def set_transport(transport: Transport) -> None:
    global _transport
    _transport = transport


def system_smtp_config() -> SMTPConfig:
    s = get_settings()
    return SMTPConfig(
        host=s.smtp_host,
        port=s.smtp_port,
        username=s.smtp_user,
        password=s.smtp_password,
        starttls=s.smtp_starttls,
        from_address=s.smtp_from,
    )


def render(template: str, **context: Any) -> tuple[str, str]:
    """Render `<template>.txt` and `<template>.html`; returns (text, html)."""
    context.setdefault("app_url", get_settings().app_url)
    text = _templates.get_template(f"{template}.txt").render(**context)
    html = _templates.get_template(f"{template}.html").render(**context)
    return text, html


def _header(value: str) -> str:
    """Line breaks in a header could add headers of their own."""
    return " ".join(value.split())


def build_message(config: SMTPConfig, email: OutgoingEmail) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = _header(config.from_address or config.username)
    msg["To"] = _header(email.to)
    msg["Subject"] = _header(email.subject)
    domain = parseaddr(msg["From"])[1].rpartition("@")[2] or "findintern.local"
    msg["Message-ID"] = make_msgid(domain=domain)
    if email.reply_to:
        msg["Reply-To"] = _header(email.reply_to)
    if email.in_reply_to:
        msg["In-Reply-To"] = _header(email.in_reply_to)
    if email.references:
        msg["References"] = _header(" ".join(email.references))
    msg.set_content(email.text)
    if email.html:
        msg.add_alternative(email.html, subtype="html")
    for att in email.attachments:
        maintype, _, subtype = att.mime.partition("/")
        msg.add_attachment(att.content, maintype=maintype, subtype=subtype, filename=att.filename)
    return msg


# Sent through the student's own mailbox, so they don't use the server's daily allowance.
PERSONAL_KINDS = frozenset({"application", "outreach", "outreach_followup", "smtp_test"})
# Can wait, and also show in the app: paused first when the allowance runs low.
ROUTINE_KINDS = frozenset({"alert", "digest", "funding", "hiring", "program_reminder"})
CODES_SHARE = 0.2  # of the daily allowance kept for sign-up codes, resets and opt-outs


async def _over_routine_budget(session: AsyncSession) -> bool:
    limit = get_settings().system_email_daily_limit
    if limit <= 0:
        return False
    since = datetime.now(UTC) - timedelta(days=1)
    sent = await session.scalar(
        select(func.count()).select_from(EmailLog).where(
            EmailLog.created_at > since, EmailLog.status == "sent",
            EmailLog.kind.not_in(PERSONAL_KINDS),
        )
    )  # fmt: skip
    return (sent or 0) >= limit - max(int(limit * CODES_SHARE), 1)


async def send_email(
    session: AsyncSession,
    email: OutgoingEmail,
    *,
    kind: str,
    user_id: uuid.UUID | None = None,
    config: SMTPConfig | None = None,
    raise_on_error: bool = False,
) -> bool:
    """Send one email and log the outcome. Returns True on success.

    The caller owns the transaction; the log row is added to `session` but not committed.
    Routine mail on the server's mailbox is skipped (logged, returns False) when the daily
    allowance is nearly used, so codes and resets still go out.
    """
    if config is None and kind in ROUTINE_KINDS and await _over_routine_budget(session):
        log.warning("daily email allowance nearly used: skipped kind=%s", kind)
        session.add(EmailLog(user_id=user_id, kind=kind, to_address=email.to,
                             subject=email.subject[:300], status="skipped",
                             error="Daily email allowance nearly used"))  # fmt: skip
        return False
    config = config or system_smtp_config()
    msg = build_message(config, email)
    email.message_id = str(msg["Message-ID"])
    entry = EmailLog(
        user_id=user_id,
        kind=kind,
        to_address=email.to,
        subject=email.subject[:300],
        message_id=str(msg["Message-ID"]),
        status="sent",
    )
    try:
        await get_transport().send(config, msg)
    except (aiosmtplib.SMTPException, OSError) as exc:
        entry.status = "failed"
        entry.error = f"{type(exc).__name__}: {exc}"[:500]
        log.warning("email send failed kind=%s: %s", kind, entry.error)
        session.add(entry)
        if raise_on_error:
            raise
        return False
    session.add(entry)
    return True


def explain_smtp_error(exc: Exception, config: SMTPConfig) -> str:
    """Turn an SMTP failure into advice a student can act on."""
    if isinstance(exc, aiosmtplib.SMTPAuthenticationError):
        hint = (
            " For Gmail, use an App Password, not your normal password."
            if "gmail" in (config.host)
            else ""
        )
        return f"The mail server rejected the email address or password.{hint}"
    if isinstance(exc, aiosmtplib.SMTPConnectError | aiosmtplib.SMTPConnectTimeoutError | OSError):
        return (
            f"Couldn't connect to {config.host}:{config.port}. Check the server name and port "
            "(usually 587 with STARTTLS, or 465)."
        )
    text = str(exc)
    if "AUTH extension is not supported" in text or "STARTTLS" in text:
        return "This server needs an encrypted connection. Turn on STARTTLS, or use port 465."
    if isinstance(exc, aiosmtplib.SMTPSenderRefused | aiosmtplib.SMTPRecipientsRefused):
        return "The mail server refused to send from this address. Check the email address."
    return f"The mail server returned an error: {text[:200]}"


def format_from(name: str, address: str) -> str:
    return formataddr((name, address)) if name else address


def personal_smtp(row: UserSettings | None) -> SMTPConfig | None:
    """The student's own mailbox, used to send applications to recruiters."""
    if row is None or not (row.smtp_host and row.smtp_username and row.smtp_password_enc):
        return None
    return SMTPConfig(
        host=row.smtp_host,
        port=row.smtp_port,
        username=row.smtp_username,
        password=decrypt_secret(row.smtp_password_enc),
        starttls=row.smtp_starttls,
        from_address=format_from(row.smtp_from_name, row.smtp_username),
    )
