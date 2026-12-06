"""Optional Telegram bot for instant job alerts.

Linking: the student opens `t.me/<bot>?start=<code>` from Settings and presses Start. The worker
polls the Bot API for updates (no public webhook is needed, so self-hosted copies work too),
finds the account whose one-time code matches, and stores the chat id. Sending /stop unlinks.
"""

import hashlib
import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import UserSettings

log = logging.getLogger(__name__)

API = "https://api.telegram.org"
LINK_TTL = timedelta(minutes=30)
MAX_MESSAGE = 4000  # Telegram's limit is 4096 characters

_transport: httpx.AsyncBaseTransport | None = None  # tests install a mock


def set_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    global _transport
    _transport = transport


def enabled() -> bool:
    config = get_settings()
    return bool(config.telegram_bot_token and config.telegram_bot_username)


def _safe(exc: Exception) -> str:
    """Error text without the bot token, which is part of every Bot API URL."""
    token = get_settings().telegram_bot_token
    return str(exc).replace(token, "***") if token else str(exc)


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def new_link(row: UserSettings, now: datetime | None = None) -> str:
    """Start linking: returns the t.me link that carries a fresh one-time code."""
    now = now or datetime.now(UTC)
    code = secrets.token_urlsafe(18)  # Telegram allows 64 characters of [A-Za-z0-9_-]
    row.telegram_link_hash, row.telegram_link_expires = _hash(code), now + LINK_TTL
    return f"https://t.me/{get_settings().telegram_bot_username}?start={code}"


async def _call(method: str, payload: dict[str, Any]) -> dict[str, Any]:
    token = get_settings().telegram_bot_token
    async with httpx.AsyncClient(transport=_transport, timeout=20) as client:
        resp = await client.post(f"{API}/bot{token}/{method}", json=payload)
    data: dict[str, Any] = resp.json()
    if not data.get("ok"):
        raise httpx.HTTPError(
            f"Telegram {method} failed: {data.get('description', resp.status_code)}"
        )
    return data


async def send_message(chat_id: str, text: str) -> bool:
    if not enabled() or not chat_id:
        return False
    try:
        await _call(
            "sendMessage",
            {"chat_id": chat_id, "text": text[:MAX_MESSAGE], "disable_web_page_preview": True},
        )
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("telegram send failed: %s", _safe(exc))
        return False
    return True


async def poll_updates(session: AsyncSession, offset: int) -> int:
    """Handle /start <code> and /stop messages. Returns the next update offset."""
    if not enabled():
        return offset
    try:
        data = await _call(
            "getUpdates", {"offset": offset, "timeout": 0, "allowed_updates": ["message"]}
        )
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("telegram poll failed: %s", _safe(exc))
        return offset
    now = datetime.now(UTC)
    for update in data.get("result", []):
        offset = max(offset, int(update.get("update_id", 0)) + 1)
        message = update.get("message") or {}
        chat = message.get("chat") or {}
        text = str(message.get("text") or "").strip()
        if chat.get("type") != "private" or "id" not in chat:
            continue
        chat_id = str(chat["id"])
        if text.startswith("/start"):
            await _link(session, chat_id, text.removeprefix("/start").strip(), now)
        elif text.startswith("/stop"):
            await _unlink(session, chat_id)
    await session.commit()
    return offset


async def _link(session: AsyncSession, chat_id: str, code: str, now: datetime) -> None:
    row = None
    if code:
        row = await session.scalar(
            select(UserSettings).where(UserSettings.telegram_link_hash == _hash(code))
        )
    if row is None or row.telegram_link_expires is None or row.telegram_link_expires < now:
        await send_message(
            chat_id,
            "This link has expired or was already used. Open FindIntern → Settings → "
            "Notifications and press “Connect Telegram” again.",
        )
        return
    row.telegram_chat_id = chat_id
    row.telegram_link_hash, row.telegram_link_expires = "", None
    await send_message(
        chat_id,
        "Connected. You'll get a message here as soon as FindIntern finds a new job from a "
        "company you follow, a saved search, or a strong match. Send /stop to turn this off.",
    )


async def _unlink(session: AsyncSession, chat_id: str) -> None:
    rows = await session.scalars(
        select(UserSettings).where(UserSettings.telegram_chat_id == chat_id)
    )
    for row in rows:
        row.telegram_chat_id = ""
    await send_message(chat_id, "Done. FindIntern won't message you here any more.")
