"""Polite follow-ups in the same thread: at most two (day 4 and day 10), stopped by any reply.

A follow-up is prepared when it's due and waits for the student to approve it, unless they
turned on automatic follow-ups for that email. It's sent as a reply to their last message, so it
lands in the same thread in the recipient's inbox.
"""

import logging
from datetime import datetime, timedelta

import aiosmtplib
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Outreach, Profile, UserSettings
from app.services import telegram
from app.services.applying.notify import send_attention
from app.services.contacts import _opted_out
from app.services.mail import OutgoingEmail, send_email
from app.services.mail.sender import explain_smtp_error, personal_smtp

log = logging.getLogger(__name__)

DELAYS = (timedelta(days=4), timedelta(days=6))  # after the email, then after the first nudge
MAX_FOLLOWUPS = len(DELAYS)


def first_followup_at(sent_at: datetime) -> datetime:
    return sent_at + DELAYS[0]


def text(o: Outreach, profile: Profile | None, n: int) -> str:
    first = o.to_name.split()[0] if o.to_name.strip() else ""
    hello = f"Hi {first}," if first else "Hi,"
    name = (profile.full_name if profile else "") or ""
    if n == 0:
        middle = ("Just bringing this back to the top of your inbox in case it got buried. I'd "
                  f"still love to help at {o.company}, and I'm happy to share anything else that "
                  "would be useful.")  # fmt: skip
    else:
        middle = ("Last note from me on this. If someone else handles internships at "
                  f"{o.company}, I'd be grateful if you could point me to them.")  # fmt: skip
    return f"{hello}\n\n{middle}\n\nThanks,\n{name}".strip()


async def prepare_due(session: AsyncSession, now: datetime) -> int:
    """Write follow-ups that are due. Approved automatically only where the student said so."""
    rows = list(
        await session.scalars(
            select(Outreach).where(
                Outreach.status == "sent", Outreach.followup_status == "",
                Outreach.next_followup_at <= now, Outreach.followups_sent < MAX_FOLLOWUPS,
            )
        )
    )  # fmt: skip
    for o in rows:
        profile = await session.get(Profile, o.user_id)
        o.followup_body = text(o, profile, o.followups_sent)
        if o.auto_followup:
            o.followup_status, o.followup_scheduled_at = "queued", now
            continue
        o.followup_status = "ready"
        await send_attention(
            session, o.user_id, f"A follow-up to {o.company} is ready",
            f"{o.company} hasn't replied yet. A short follow-up is ready: check it and send it.",
            f"/outreach?id={o.id}", "Review the follow-up",
        )  # fmt: skip
        settings = await session.get(UserSettings, o.user_id)
        if settings and settings.telegram_chat_id and telegram.enabled():
            await telegram.send_message(
                settings.telegram_chat_id,
                f"{o.company} hasn't replied yet. Your follow-up, in the same thread:\n\n"
                f"{o.followup_body[:1500]}",
                [[telegram.action("✉️ Send follow-up", f"fs:{o.id}"),
                  telegram.action("No more", f"fx:{o.id}")]],
            )  # fmt: skip
    await session.commit()
    return len(rows)


def _reply_subject(subject: str) -> str:
    return subject if subject.lower().startswith("re:") else f"Re: {subject}"


async def send_one(session: AsyncSession, o: Outreach, now: datetime) -> str:
    settings = await session.get(UserSettings, o.user_id)
    config = personal_smtp(settings) if settings and settings.smtp_verified else None
    if config is None or await _opted_out(session, [o.to_address]):
        o.followup_status = "ready"
        o.error = "Connect and test your email in Settings to send." if config is None else (
            "The owner of this address asked not to be contacted.")  # fmt: skip
        await session.commit()
        return "blocked"
    refs = [str(r) for r in (o.thread_refs or [])] or ([o.message_id] if o.message_id else [])
    outgoing = OutgoingEmail(
        to=o.to_address, subject=_reply_subject(o.subject), text=o.followup_body,
        reply_to=config.username, in_reply_to=refs[-1] if refs else "", references=refs,
    )  # fmt: skip
    o.followup_status = "sending"
    await session.commit()
    try:
        await send_email(session, outgoing, kind="outreach_followup", user_id=o.user_id,
                         config=config, raise_on_error=True)  # fmt: skip
    except (aiosmtplib.SMTPException, OSError) as exc:
        o.followup_status, o.error = "ready", explain_smtp_error(exc, config)[:1000]
        await session.commit()
        return "error"
    o.thread_refs = [*refs, outgoing.message_id]
    o.followups_sent += 1
    o.followup_status, o.followup_body, o.followup_scheduled_at, o.error = "", "", None, ""
    o.next_followup_at = (
        now + DELAYS[o.followups_sent] if o.followups_sent < MAX_FOLLOWUPS else None
    )
    await session.commit()
    return "sent"


async def dispatch_due(session: AsyncSession, now: datetime) -> dict[str, int]:
    rows = list(
        await session.scalars(
            select(Outreach).where(
                Outreach.status == "sent", Outreach.followup_status == "queued",
                Outreach.followup_scheduled_at <= now,
            ).limit(200).with_for_update(skip_locked=True)
        )
    )  # fmt: skip
    results: dict[str, int] = {}
    seen = set()
    for o in rows:
        if o.user_id in seen:
            continue
        seen.add(o.user_id)
        outcome = await send_one(session, o, now)
        results[outcome] = results.get(outcome, 0) + 1
    return results
