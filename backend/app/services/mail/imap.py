"""Noticing replies in the student's own inbox, read-only.

Only messages that answer an email FindIntern sent are looked at: their headers are matched
against the Message-IDs we stored, and for those (and bounces) the first 2 KB of text is read to
tell a reply from an out-of-office or a bounce. (Emails from job sites about applications the
student finished there are read separately, in `platforms`.) Nothing from the inbox is stored
except what kind of reply it was and when. The connection uses the same app password as sending,
over TLS.
"""

import asyncio
import contextlib
import email
import imaplib
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from email.message import Message
from email.utils import parsedate_to_datetime

from app.netguard import TargetRefused, private_smtp_allowed, resolves_public

TIMEOUT = 20
MAX_MESSAGES = 400  # newest messages in the window that are checked per sync
SNIPPET = 2048
_MSGID = re.compile(r"<[^<>\s]{3,300}>")
_HOSTS = {
    "smtp.gmail.com": "imap.gmail.com",
    "smtp.office365.com": "outlook.office365.com",
    "smtp-mail.outlook.com": "outlook.office365.com",
    "smtp.mail.yahoo.com": "imap.mail.yahoo.com",
}
_AUTO_SUBJECT = re.compile(r"^(out of (the )?office|automatic reply|auto(matic)?[- ]?reply|auto:|"
                           r"away from)", re.I)  # fmt: skip
_BOUNCE_FROM = re.compile(r"mailer-daemon|postmaster|mail delivery", re.I)
_BOUNCE_SUBJECT = re.compile(r"undeliver|delivery status notification|delivery (has )?failed|"
                             r"returned mail|failure notice", re.I)  # fmt: skip
_NEGATIVE = re.compile(r"\b(not hiring|no (open )?(positions|openings|roles|internships)|"
                       r"unfortunately|not (be )?able to|position has been filled|not moving "
                       r"forward|won't be (moving|able)|not a fit|no longer)\b", re.I)  # fmt: skip
_POSITIVE = re.compile(r"\b(interview|schedule|calendly|cal\.com|next steps?|let'?s (talk|chat|"
                       r"connect)|hop on a call|free (on|this|next)|available (on|this|next)|"
                       r"send (me|us) your|would love to|happy to (chat|talk|connect)|"
                       r"assignment|take-home)\b", re.I)  # fmt: skip


def imap_host_for(smtp_host: str) -> str:
    host = smtp_host.strip().lower()
    if host in _HOSTS:
        return _HOSTS[host]
    return re.sub(r"^smtp([.-])", r"imap\1", host)


@dataclass
class Reply:
    answers: str  # the Message-ID of ours it answers
    kind: str  # positive | negative | neutral | auto | bounce
    received_at: datetime | None


def classify(msg: Message, snippet: str) -> str:
    sender = msg.get("From", "")
    subject = msg.get("Subject", "")
    if _BOUNCE_FROM.search(sender) or _BOUNCE_SUBJECT.search(subject):
        return "bounce"
    if (msg.get("Auto-Submitted", "no").lower() not in ("", "no")) or _AUTO_SUBJECT.search(subject):
        return "auto"
    # Ignore the quoted original below the reply.
    text = re.split(r"\n\s*(On .{5,80} wrote:|-{2,}\s*Original Message|>)", snippet, maxsplit=1)[0]
    if _NEGATIVE.search(text):
        return "negative"
    if _POSITIVE.search(text):
        return "positive"
    return "neutral"


def _ids(value: str) -> set[str]:
    return set(_MSGID.findall(value or ""))


@dataclass
class ImapConfig:
    host: str
    port: int
    username: str
    password: str


Fetcher = Callable[[ImapConfig, set[str], datetime], list[Reply]]


def _text_of(raw: bytes) -> str:
    return raw.decode("utf-8", "replace")


def fetch_replies_blocking(config: ImapConfig, ours: set[str], since: datetime) -> list[Reply]:
    """Replies (and bounces) to any of `ours` that arrived since `since`. Read-only."""
    if not ours:
        return []
    conn = imaplib.IMAP4_SSL(config.host, config.port, timeout=TIMEOUT)
    try:
        conn.login(config.username, config.password)
        conn.select("INBOX", readonly=True)
        day = (since - timedelta(days=1)).strftime("%d-%b-%Y")
        status, data = conn.uid("SEARCH", f"SINCE {day}")
        if status != "OK" or not data or not data[0]:
            return []
        uids = data[0].split()[-MAX_MESSAGES:]
        status, rows = conn.uid(
            "FETCH", b",".join(uids).decode(),
            "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE IN-REPLY-TO REFERENCES AUTO-SUBMITTED)])",
        )  # fmt: skip
        if status != "OK":
            return []
        candidates: list[tuple[bytes, Message]] = []
        for row in rows:
            if not isinstance(row, tuple):
                continue
            uid_match = re.search(rb"UID (\d+)", row[0])
            if uid_match:
                candidates.append((uid_match.group(1), email.message_from_bytes(row[1])))
        replies: list[Reply] = []
        for uid, headers in candidates:
            answered = (
                _ids(headers.get("In-Reply-To", "")) | _ids(headers.get("References", ""))
            ) & ours
            bounce_like = bool(_BOUNCE_FROM.search(headers.get("From", "")))
            if not answered and not bounce_like:
                continue
            status, body = conn.uid("FETCH", uid.decode(), f"(BODY.PEEK[TEXT]<0.{SNIPPET * 2}>)")
            snippet = ""
            if status == "OK":
                snippet = "".join(_text_of(p[1]) for p in body if isinstance(p, tuple))
            if not answered:  # a bounce quotes the original's Message-ID in its text
                answered = _ids(snippet) & ours
                if not answered:
                    continue
            try:
                received = parsedate_to_datetime(headers.get("Date", ""))
            except (TypeError, ValueError):
                received = None
            kind = classify(headers, snippet[:SNIPPET])
            replies += [Reply(mid, kind, received) for mid in sorted(answered)]
        return replies
    finally:
        with contextlib.suppress(imaplib.IMAP4.error, OSError):
            conn.logout()


def login_blocking(config: ImapConfig) -> None:
    conn = imaplib.IMAP4_SSL(config.host, config.port, timeout=TIMEOUT)
    try:
        conn.login(config.username, config.password)
        conn.select("INBOX", readonly=True)
    finally:
        with contextlib.suppress(imaplib.IMAP4.error, OSError):
            conn.logout()


def imap_login(config: ImapConfig) -> None:
    _login(config)


_login: Callable[[ImapConfig], None] = login_blocking
_fetcher: Fetcher = fetch_replies_blocking


def set_fetcher(fetcher: Fetcher | None, login: Callable[[ImapConfig], None] | None = None) -> None:
    """Tests swap in a fake inbox."""
    global _fetcher, _login
    _fetcher = fetcher or fetch_replies_blocking
    _login = login or login_blocking


async def check_host(host: str) -> None:
    if not private_smtp_allowed() and not await resolves_public(host):
        raise TargetRefused(f"Couldn't find a public mail server called {host}.")


async def fetch_replies(config: ImapConfig, ours: set[str], since: datetime) -> list[Reply]:
    await check_host(config.host)
    return await asyncio.to_thread(_fetcher, config, ours, since)
