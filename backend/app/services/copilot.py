"""The Telegram co-pilot: daily picks with buttons, and quick commands.

Every action is the student's own: a button only works in the private chat linked to their
account, and only on their own matches and emails. "Draft email" writes a draft (it doesn't send
it); "Send" queues it exactly as the web Send button would, with the same checks and limits.

Commands: /picks (today's picks now), /status, /pause, /resume, /help.
"""

import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import quote

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Application, Job, Match, Outreach, Preferences, User, UserSettings
from app.schemas.preferences import PreferencesData
from app.services import outreach as outreach_service
from app.services import telegram
from app.services.applying.digest import _local_now
from app.services.applying.service import ApplyError
from app.services.outreach.quality import BLOCK_BELOW
from app.services.signals import latest_by_company

PICKS = 3
PICK_MIN_SCORE = 60
PREVIEW = 700  # characters of a draft shown in the chat

HELP = (
    "FindIntern on Telegram:\n"
    "Just type what you want, like “react internships in Pune above 15k”, and get jobs back.\n"
    "/picks: today's best new matches, with buttons\n"
    "/status: what's sent, waiting and replied\n"
    "/pause: stop all sending (and picks) until /resume\n"
    "/stop: disconnect Telegram"
)


def _app_link(path: str) -> str:
    return f"{get_settings().app_url}{path}"


async def _owner(session: AsyncSession, chat_id: str) -> User | None:
    settings = await session.scalar(
        select(UserSettings).where(UserSettings.telegram_chat_id == chat_id)
    )
    if settings is None:
        return None
    user = await session.get(User, settings.user_id)
    return user if user is not None and user.is_active else None


async def _prefs(session: AsyncSession, user_id: uuid.UUID) -> tuple[Preferences, PreferencesData]:
    row = await session.get(Preferences, user_id)
    if row is None:
        row = Preferences(user_id=user_id, data={})
        session.add(row)
    return row, PreferencesData.model_validate(row.data or {})


# ---- Picks -----------------------------------------------------------------------------------


async def _candidates(session: AsyncSession, user_id: uuid.UUID) -> list[tuple[Match, Job]]:
    applied = select(Application.job_id).where(Application.user_id == user_id)
    rows = await session.execute(
        select(Match, Job).join(Job, Job.id == Match.job_id)
        .where(Match.user_id == user_id, Match.decision == "new", Match.picked_at.is_(None),
               Match.score >= PICK_MIN_SCORE, Job.status == "open", Job.id.not_in(applied))
        .order_by(Match.score.desc(), Job.first_seen.desc()).limit(PICKS)
    )  # fmt: skip
    return [(m, j) for m, j in rows.all()]


def _pick_text(match: Match, job: Job, signal_title: str) -> str:
    where = " · ".join(x for x in (job.location or job.city, job.stipend_text) if x)
    lines = [f"⭐ {match.score}/100 · {job.role} at {job.company}"]
    if where:
        lines.append(where)
    summary = str((match.reasons or {}).get("summary") or "")
    if summary:
        lines.append(f"Why: {summary[:300]}")
    gaps = (match.reasons or {}).get("gaps") or []
    if gaps:
        lines.append(f"Missing: {str(gaps[0])[:150]}")
    if signal_title:
        lines.append(f"📈 {signal_title[:200]}")
    lines.append(_app_link(f"/matches?id={match.id}"))
    return "\n".join(lines)


async def send_picks(session: AsyncSession, user_id: uuid.UUID, now: datetime) -> int:
    """Send up to `PICKS` new matches not picked before, each with buttons. Returns how many."""
    settings = await session.get(UserSettings, user_id)
    if settings is None or not settings.telegram_chat_id:
        return 0
    settings.last_picks_at = now
    picks = await _candidates(session, user_id)
    if not picks:
        await session.commit()
        return 0
    signals = await latest_by_company(session, [j.company_norm for _, j in picks], now)
    noun = "match" if len(picks) == 1 else "matches"
    await telegram.send_message(settings.telegram_chat_id, f"Today's best new {noun}:")
    for match, job in picks:
        signal = signals.get(job.company_norm)
        await telegram.send_message(
            settings.telegram_chat_id,
            _pick_text(match, job, signal.title if signal else ""),
            [[telegram.action("✍️ Draft email", f"pd:{match.id}"),
              telegram.action("⭐ Save", f"ps:{match.id}"),
              telegram.action("Skip", f"px:{match.id}")]],
        )  # fmt: skip
        match.picked_at = now
    await session.commit()
    return len(picks)


def picks_due_for(settings: UserSettings, now: datetime) -> bool:
    if not (settings.telegram_chat_id and settings.picks_enabled):
        return False
    local = _local_now(settings.timezone, now)
    if local.hour < settings.picks_hour:
        return False
    last = settings.last_picks_at
    return last is None or _local_now(settings.timezone, last).date() < local.date()


async def picks_due(session: AsyncSession, now: datetime | None = None) -> int:
    """Hourly: daily picks for students whose chosen hour has come. Returns students messaged."""
    now = now or datetime.now(UTC)
    if not telegram.enabled():
        return 0
    rows = (
        await session.execute(
            select(UserSettings).join(User, User.id == UserSettings.user_id)
            .where(UserSettings.telegram_chat_id != "", UserSettings.picks_enabled,
                   User.is_active, User.verified_at.is_not(None))
        )
    ).scalars().all()  # fmt: skip
    sent = 0
    for settings in rows:
        if not picks_due_for(settings, now):
            continue
        _, prefs = await _prefs(session, settings.user_id)
        if prefs.paused:
            continue
        if await send_picks(session, settings.user_id, now):
            sent += 1
    return sent


# ---- Status ----------------------------------------------------------------------------------


async def status_text(session: AsyncSession, user_id: uuid.UUID, now: datetime) -> str:
    _, prefs = await _prefs(session, user_id)
    apps, outreach = await outreach_service.emails_sent_today(session, user_id, now)

    async def count(*where: object) -> int:
        return int(await session.scalar(select(func.count()).where(*where)) or 0)  # type: ignore[arg-type]

    drafts = await count(Outreach.user_id == user_id, Outreach.status == "draft")
    followups = await count(Outreach.user_id == user_id, Outreach.followup_status == "ready")
    waiting = await count(Application.user_id == user_id,
                          Application.status.in_(("ready", "needs_action")))  # fmt: skip
    week = now - timedelta(days=7)
    replied_o = await count(Outreach.user_id == user_id, Outreach.replied_at > week)
    positive = await count(Outreach.user_id == user_id, Outreach.replied_at > week,
                           Outreach.reply_kind == "positive")  # fmt: skip
    replied_a = await count(Application.user_id == user_id, Application.replied_at > week)
    lines = [
        "⏸ FindIntern is paused. Send /resume to start again." if prefs.paused
        else "▶️ FindIntern is running.",
        f"Sent in the last 24 h: {apps + outreach} of {prefs.daily_cap}",
        f"Outreach drafts: {drafts} · Follow-ups ready: {followups}",
        f"Applications waiting for you: {waiting}",
        f"Replies this week: {replied_o + replied_a}"
        + (f" ({positive} interested)" if positive else ""),
        _app_link("/outcomes"),
    ]  # fmt: skip
    return "\n".join(lines)


# ---- Commands and buttons --------------------------------------------------------------------


async def command(session: AsyncSession, chat_id: str, text: str, now: datetime) -> None:
    user = await _owner(session, chat_id)
    if user is None:
        await telegram.send_message(chat_id, "This chat isn't connected. Connect it from "
                                             "FindIntern → Settings → Notifications.")  # fmt: skip
        return
    name = text.split()[0].split("@")[0].lower()
    if name == "/picks":
        if not await send_picks(session, user.id, now):
            await telegram.send_message(chat_id, "No new strong matches right now. You'll get "
                                                 "them here as soon as there are.")  # fmt: skip
    elif name == "/status":
        await telegram.send_message(chat_id, await status_text(session, user.id, now))
    elif name in ("/pause", "/resume"):
        row, prefs = await _prefs(session, user.id)
        row.data = {**(row.data or {}), "paused": name == "/pause"}
        await session.commit()
        await telegram.send_message(chat_id, "Paused: nothing will be sent until you send "
                                             "/resume." if name == "/pause" else
                                             "Running again.")  # fmt: skip
    else:
        await telegram.send_message(chat_id, HELP)


ANSWER_JOBS = 5


async def answer(session: AsyncSession, chat_id: str, text: str) -> None:
    """A plain message is a question: "react internships near me above 15k". Reply with the
    best few open jobs for it, read the same way as the web's search box."""
    from app.api.jobs import filtered_jobs, job_order_by
    from app.services.ask import ask

    user = await _owner(session, chat_id)
    if user is None:
        await telegram.send_message(chat_id, "This chat isn't connected. Connect it from "
                                             "FindIntern → Settings → Notifications.")  # fmt: skip
        return
    u = await ask(session, text, user_id=user.id, allow_ai=True)
    jobs = list(
        await session.scalars(
            filtered_jobs(u.q, job_type=u.job_type, workplace=u.workplace, paid_only=u.paid_only,
                          min_stipend=u.min_stipend, max_age_days=u.max_age_days,
                          location=u.location, max_years=u.max_years)
            .order_by(*job_order_by("relevance", u.q)).limit(ANSWER_JOBS)
        )
    )  # fmt: skip
    lines = [u.summary]
    if u.note:
        lines.append(u.note)
    for i, job in enumerate(jobs, 1):
        where = " · ".join(x for x in (job.location or job.city, job.stipend_text) if x)
        lines.append(f"\n{i}. {job.role} at {job.company}" + (f"\n{where}" if where else ""))
        lines.append(job.apply_url or job.url)
    if u.total > len(jobs):
        lines.append(f"\nSee all {u.total}: {_app_link('/jobs?q=' + quote(text))}")
    await telegram.send_message(chat_id, "\n".join(lines)[:4000])


async def _draft_message(chat_id: str, o: Outreach) -> None:
    body = o.body if len(o.body) <= PREVIEW else o.body[:PREVIEW].rsplit(" ", 1)[0] + " …"
    text = (f"Draft to {o.company} ({o.to_address or 'no address yet'}), "
            f"reply-worthiness {o.quality}/100\n\nSubject: {o.subject}\n\n{body}")  # fmt: skip
    edit = telegram.link("✏️ Edit on web", _app_link(f"/outreach?id={o.id}"))
    sendable = o.to_address and o.quality >= BLOCK_BELOW
    first_row: list[telegram.Button | None] = (
        [telegram.action("✉️ Send", f"os:{o.id}"), edit] if sendable else [edit]
    )
    if not sendable:
        why = "add who it goes to" if not o.to_address else "it needs work before sending"
        text += f"\n\nOpen it on the web to finish: {why}. {_app_link(f'/outreach?id={o.id}')}"
    discard: list[telegram.Button | None] = [telegram.action("🗑 Discard", f"ox:{o.id}")]
    await telegram.send_message(chat_id, text, [first_row, discard])


async def button(session: AsyncSession, chat_id: str, data: str, now: datetime) -> str:
    """Handle a button press. Returns the short notice Telegram shows."""
    user = await _owner(session, chat_id)
    act, _, raw_id = data.partition(":")
    try:
        target = uuid.UUID(raw_id)
    except ValueError:
        return "This button has expired."
    if user is None:
        return "This chat isn't connected any more."

    if act in ("pd", "ps", "px"):
        match = await session.get(Match, target)
        if match is None or match.user_id != user.id:
            return "That match is gone."
        if act == "ps":
            match.decision = "shortlisted"
            await session.commit()
            return "Saved to your shortlist."
        if act == "px":
            match.decision = "dismissed"
            await session.commit()
            return "Skipped."
        try:
            o = await outreach_service.create(session, user, job_id=match.job_id)
        except ApplyError as exc:
            if not exc.code.startswith("exists:"):
                await telegram.send_message(chat_id, str(exc))
                return "Couldn't write a draft."
            existing = await session.get(Outreach, uuid.UUID(exc.code.split(":", 1)[1]))
            if existing is None:
                return "Couldn't write a draft."
            o = existing
        await _draft_message(chat_id, o)
        return "Draft ready below."

    o_row = await session.get(Outreach, target)
    if o_row is None or o_row.user_id != user.id:
        return "That email is gone."
    if act == "os":
        if o_row.status != "draft":
            return "This email isn't a draft any more."
        check = await outreach_service.send_check(session, o_row, now)
        if not check.ok:
            await telegram.send_message(chat_id, check.message)
            return "Not sent."
        await outreach_service.queue(session, o_row, now)
        await session.commit()
        return "Queued: it goes out from your email in a minute or two."
    if act == "ox":
        if o_row.status != "draft":
            return "Only drafts can be discarded."
        await session.delete(o_row)
        await session.commit()
        return "Discarded."
    if act == "fs":
        if o_row.status != "sent" or o_row.followup_status != "ready":
            return "There's no follow-up waiting."
        o_row.followup_status, o_row.followup_scheduled_at = "queued", now
        await session.commit()
        return "Follow-up queued, in the same thread."
    if act == "fx":
        if o_row.followup_status in ("queued", "sending"):
            return "That follow-up is already on its way."
        o_row.followup_status, o_row.followup_body, o_row.next_followup_at = "", "", None
        await session.commit()
        return "No more follow-ups for this one."
    return "This button has expired."
