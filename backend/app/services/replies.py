"""Matching replies in students' inboxes to the emails FindIntern sent for them.

A reply moves an outreach email to Replied (and stops its follow-ups), and an application to
Replied, so students see real outcomes. Positive replies are passed on right away. Out-of-office
answers are ignored; bounces mark the email as undelivered.
"""

import imaplib
import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Application, Job, Outreach, UserSettings
from app.netguard import TargetRefused
from app.security import decrypt_secret
from app.services import telegram
from app.services.applying.notify import send_attention
from app.services.applying.state import transition
from app.services.mail.imap import ImapConfig, Reply, fetch_replies, imap_host_for

log = logging.getLogger(__name__)

WINDOW = timedelta(days=30)  # replies to emails sent longer ago aren't looked for
SAY = {"positive": "replied, and it looks promising", "neutral": "replied",
       "negative": "replied"}  # fmt: skip


def imap_config(settings: UserSettings) -> ImapConfig | None:
    if not (settings.imap_enabled and settings.smtp_username and settings.smtp_password_enc):
        return None
    return ImapConfig(
        host=settings.imap_host or imap_host_for(settings.smtp_host),
        port=settings.imap_port or 993,
        username=settings.smtp_username,
        password=decrypt_secret(settings.smtp_password_enc),
    )


async def _notify(session: AsyncSession, user_id: uuid.UUID, company: str, kind: str,
                  path: str, prep_path: str) -> None:  # fmt: skip
    if kind not in ("positive", "neutral"):
        return
    message = f"{company} {SAY[kind]}. Open your inbox to read it."
    label = "Open FindIntern"
    if kind == "positive":
        message += (" Your interview prep pack is ready: the company's news, your strongest "
                    "stories and likely questions.")  # fmt: skip
        label, path = "Prepare", prep_path
    await send_attention(session, user_id, f"{company} replied", message, path, label)
    settings = await session.get(UserSettings, user_id)
    if settings and settings.telegram_chat_id and telegram.enabled():
        await telegram.send_message(settings.telegram_chat_id,
                                    f"📬 {message}\n{get_settings().app_url}{path}")  # fmt: skip


async def sync_user(session: AsyncSession, user_id: uuid.UUID, now: datetime) -> int:
    """Check one student's inbox. Returns how many emails got a (new) reply."""
    settings = await session.get(UserSettings, user_id)
    config = imap_config(settings) if settings else None
    if settings is None or config is None:
        return 0
    since = now - WINDOW
    outreach = list(
        await session.scalars(
            select(Outreach).where(Outreach.user_id == user_id, Outreach.status == "sent",
                                   Outreach.sent_at > since)
        )
    )  # fmt: skip
    apps = list(
        await session.scalars(
            select(Application).where(Application.user_id == user_id,
                                      Application.status == "submitted",
                                      Application.message_id != "",
                                      Application.submitted_at > since)
        )
    )  # fmt: skip
    ours: dict[str, Outreach | Application] = {}
    for o in outreach:
        for mid in [o.message_id, *(o.thread_refs or [])]:
            if mid:
                ours[str(mid)] = o
    for a in apps:
        ours[a.message_id] = a
    if not ours:
        settings.imap_checked_at = now
        await session.commit()
        return 0
    sent = [o.sent_at for o in outreach if o.sent_at] + [
        a.submitted_at for a in apps if a.submitted_at
    ]
    oldest = min([*sent, now])
    try:
        replies: list[Reply] = await fetch_replies(config, set(ours), oldest)
    except (imaplib.IMAP4.error, OSError, TargetRefused) as exc:
        settings.imap_error = f"Couldn't read your inbox: {exc}"[:500]
        settings.imap_checked_at = now
        await session.commit()
        return 0
    settings.imap_error, settings.imap_checked_at = "", now
    changed = 0
    for reply in replies:
        row = ours.get(reply.answers)
        if row is None or reply.kind == "auto":
            continue
        if isinstance(row, Outreach):
            if row.status != "sent":
                continue
            row.next_followup_at, row.followup_status, row.followup_body = None, "", ""
            if reply.kind == "bounce":
                row.status, row.error = "failed", "Bounced: this address doesn't accept email."
            else:
                row.status, row.replied_at, row.reply_kind = (
                    "replied",
                    reply.received_at or now,
                    reply.kind,
                )
                await _notify(session, user_id, row.company, reply.kind, f"/outreach?id={row.id}",
                              f"/prep?outreach={row.id}")  # fmt: skip
            changed += 1
        else:
            if row.status != "submitted":
                continue
            if reply.kind == "bounce":
                row.action_reason = "This email bounced: the address doesn't accept email."
                row.error = row.action_reason
                continue
            row.replied_at, row.reply_kind = reply.received_at or now, reply.kind
            transition(session, row, "replied", note=f"The company replied ({reply.kind}).",
                       data={"reply_kind": reply.kind})  # fmt: skip
            job = await session.get(Job, row.job_id)
            await _notify(session, user_id, job.company if job else "A company", reply.kind,
                          "/applications", f"/prep?application={row.id}")  # fmt: skip
            changed += 1
    await session.commit()
    return changed


async def sync_all(session: AsyncSession, now: datetime) -> int:
    users = list(
        await session.scalars(select(UserSettings.user_id).where(UserSettings.imap_enabled))
    )
    total = 0
    for user_id in users:
        try:
            total += await sync_user(session, user_id, now)
        except Exception:
            log.exception("reply sync failed for %s", user_id)
            await session.rollback()
    return total
