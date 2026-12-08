"""Matching replies in students' inboxes to the emails FindIntern sent for them.

A reply moves an outreach email to Replied (and stops its follow-ups), and an application to
Replied, so students see real outcomes. Applications the student finished on a job site
(Internshala and the like) move on from that site's own emails (see `mail.platforms`).
Positive replies are passed on right away. Out-of-office answers are ignored; bounces mark the
email as undelivered.
"""

import imaplib
import logging
import re
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Application, ApplicationEvent, Job, Outreach, UserSettings
from app.netguard import TargetRefused
from app.security import decrypt_secret
from app.services import telegram
from app.services.applying.notify import send_attention
from app.services.applying.state import transition
from app.services.mail.imap import ImapConfig, Reply, fetch_replies, imap_host_for
from app.services.mail.platforms import PlatformMail, fetch_platform_mail
from app.services.mail.platforms import classify as classify_platform
from app.sources import SOURCES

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


PLATFORM_WINDOW = timedelta(days=60)  # applications finished on a job site, tracked this long
_SAID = {"applied": "confirmed your application", "shortlisted": "shortlisted you",
         "rejected": "said no this time", "offer": "sent good news"}  # fmt: skip


def _words(text: str) -> str:
    return f" {re.sub(r'[^a-z0-9]+', ' ', text.lower())} "


def _pick(
    mail: PlatformMail, apps: list[tuple[Application, Job]]
) -> tuple[Application, Job] | None:
    """The student's application this email is about: its company is named in it. Several at
    one company: the one whose role shares most words with the email, then the newest."""
    text = _words(f"{mail.subject} {mail.text}")
    named = [(a, j) for a, j in apps if len(a.company_norm) >= 3 and f" {a.company_norm} " in text]
    if not named:
        return None

    def fit(pair: tuple[Application, Job]) -> tuple[int, int, datetime]:
        app, job = pair
        source = SOURCES.get(job.source)
        same_site = int(bool(source) and source.display_name == mail.site)  # type: ignore[union-attr]
        role = sum(1 for w in set(_words(job.role).split()) if len(w) > 2 and f" {w} " in text)
        return same_site, role, app.created_at

    return max(named, key=fit)


async def track_platform_mail(
    session: AsyncSession, user_id: uuid.UUID, mails: list[PlatformMail],
    apps: list[tuple[Application, Job]], now: datetime,
) -> int:  # fmt: skip
    """Move applications the student finished on a job site along from that site's emails:
    applied, shortlisted (a positive reply), not selected or an offer. Returns how many changed."""
    changed = 0
    for mail in sorted(mails, key=lambda m: m.received_at or now):
        kind = classify_platform(mail.subject, mail.text)
        pair = _pick(mail, apps) if kind else None
        if kind is None or pair is None:
            continue
        app, job = pair
        note = f"{mail.site} {_SAID[kind]}."
        before = (app.status, app.result)
        if app.status == "needs_action":
            transition(session, app, "submitted", note=note)
        if kind == "shortlisted" and app.status == "submitted":
            app.replied_at, app.reply_kind = mail.received_at or now, "positive"
            transition(session, app, "replied", note=note, data={"reply_kind": "positive"})
            await _notify(session, user_id, job.company, "positive", "/applications",
                          f"/prep?application={app.id}")  # fmt: skip
        elif kind in ("rejected", "offer") and app.result in ("", "interview"):
            app.result, app.result_at = kind, mail.received_at or now
            session.add(ApplicationEvent(application_id=app.id, from_status=app.status,
                                         to_status=app.status, actor="system", note=note,
                                         data={"result": kind}))  # fmt: skip
        if (app.status, app.result) != before:
            changed += 1
    return changed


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
    elsewhere = [
        (app, job)
        for app, job in (
            await session.execute(
                select(Application, Job).join(Job, Job.id == Application.job_id)
                .where(Application.user_id == user_id, Application.channel == "handoff",
                       Application.status.in_(("needs_action", "submitted", "replied")),
                       Application.created_at > now - PLATFORM_WINDOW)
            )
        ).all()
    ]  # fmt: skip
    if not ours and not elsewhere:
        settings.imap_checked_at = now
        await session.commit()
        return 0
    sent = [o.sent_at for o in outreach if o.sent_at] + [
        a.submitted_at for a in apps if a.submitted_at
    ]
    oldest = min([*sent, now])
    try:
        replies: list[Reply] = await fetch_replies(config, set(ours), oldest) if ours else []
        mails = (
            await fetch_platform_mail(config, min(a.created_at for a, _ in elsewhere))
            if elsewhere
            else []
        )
    except (imaplib.IMAP4.error, OSError, TargetRefused) as exc:
        settings.imap_error = f"Couldn't read your inbox: {exc}"[:500]
        settings.imap_checked_at = now
        await session.commit()
        return 0
    settings.imap_error, settings.imap_checked_at = "", now
    changed = await track_platform_mail(session, user_id, mails, elsewhere, now)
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
