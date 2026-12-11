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
from app.db import release_idle_connection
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


def fallback_smtp_config() -> SMTPConfig | None:
    s = get_settings()
    if not s.smtp_fallback_host:
        return None
    return SMTPConfig(
        host=s.smtp_fallback_host,
        port=s.smtp_fallback_port,
        username=s.smtp_fallback_user,
        password=s.smtp_fallback_password,
        starttls=s.smtp_fallback_starttls,
        from_address=s.smtp_fallback_from or s.smtp_from,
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
ROUTINE_KINDS = frozenset(
    {"alert", "digest", "funding", "hiring", "program_reminder", "setup_reminder"}
)
CODES_SHARE = 0.2  # of the daily allowance kept for sign-up codes, resets and opt-outs


async def _system_sent_today(session: AsyncSession) -> int:
    since = datetime.now(UTC) - timedelta(days=1)
    sent = await session.scalar(
        select(func.count()).select_from(EmailLog).where(
            EmailLog.created_at > since, EmailLog.status == "sent",
            EmailLog.kind.not_in(PERSONAL_KINDS),
        )
    )  # fmt: skip
    return sent or 0


def _system_allowance() -> int:
    """Emails a day the server's accounts allow together; 0 = no limit."""
    s = get_settings()
    if s.system_email_daily_limit <= 0:
        return 0
    if s.smtp_fallback_host:
        if s.system_email_fallback_daily_limit <= 0:
            return 0
        return s.system_email_daily_limit + s.system_email_fallback_daily_limit
    return s.system_email_daily_limit


async def _over_routine_budget(session: AsyncSession) -> bool:
    limit = _system_allowance()
    if limit <= 0:
        return False
    sent = await _system_sent_today(session)
    return sent >= limit - max(int(limit * CODES_SHARE), 1)


async def _system_configs(session: AsyncSession) -> list[SMTPConfig]:
    """The server's accounts in the order to try them: the fallback goes first once the main
    account's allowance is used up, because the main provider would only refuse."""
    primary, fallback = system_smtp_config(), fallback_smtp_config()
    if fallback is None:
        return [primary]
    limit = get_settings().system_email_daily_limit
    if limit > 0 and await _system_sent_today(session) >= limit:
        return [fallback, primary]
    return [primary, fallback]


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
    configs = [config] if config is not None else await _system_configs(session)
    entry = EmailLog(
        user_id=user_id, kind=kind, to_address=email.to, subject=email.subject[:300], status="sent"
    )
    errors: list[str] = []
    await release_idle_connection()  # sending can take seconds; don't hold a connection meanwhile
    for attempt in configs:
        msg = build_message(attempt, email)
        email.message_id = entry.message_id = str(msg["Message-ID"])
        try:
            await get_transport().send(attempt, msg)
        except (aiosmtplib.SMTPException, OSError) as exc:
            errors.append(f"{attempt.host}: {type(exc).__name__}: {exc}")
            log.warning("email send failed kind=%s via %s: %s", kind, attempt.host, errors[-1])
            if attempt is configs[-1]:
                entry.status = "failed"
                entry.error = "; ".join(errors)[:500]
                session.add(entry)
                if raise_on_error:
                    raise
                return False
            continue
        if errors:  # delivered by the other account
            entry.error = f"sent via {attempt.host} after: {'; '.join(errors)}"[:500]
        session.add(entry)
        return True
    return False  # pragma: no cover - configs is never empty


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
