"""Updates from job sites in the student's inbox: "you applied", "you're shortlisted", "not this
time". FindIntern can't submit on Internshala, Naukri, Indeed or LinkedIn, so these emails are
how it learns what happened to an application the student finished there.

Only mail from those sites' own domains is read (an IMAP search on the sender), at most the
newest `MAX_MESSAGES`, and only its subject and first few KB of text. Nothing from it is stored
except the status change it causes on the student's own application.
"""

import contextlib
import email
import html
import imaplib
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from email.header import decode_header, make_header
from email.message import Message
from email.utils import parsedate_to_datetime

from app.services.mail.imap import TIMEOUT, ImapConfig

MAX_MESSAGES = 60
PEEK_BYTES = 120_000  # enough for the text part of a notification email
TEXT_CHARS = 6000

# Sender domain -> site name. An IMAP FROM search matches these as substrings.
PLATFORMS = {
    "internshala.com": "Internshala",
    "naukri.com": "Naukri",
    "indeed.com": "Indeed",
    "indeedemail.com": "Indeed",
    "linkedin.com": "LinkedIn",
    "unstop.com": "Unstop",
    "wellfound.com": "Wellfound",
    "foundit.in": "foundit",
}

# Job alerts and newsletters from the same sites name many companies: never act on them.
_DIGEST = re.compile(
    r"\b(recommended|for you|new (internships|jobs|openings)|job alerts?|jobs? matching|"
    r"matching (jobs|internships)|weekly|daily digest|newsletter|trending|top companies|"
    r"apply (now|before)|hiring now|last date|webinar|course|training|offer ends|% off|tips|"
    r"how to|guide)\b",
    re.I,
)
_REJECTED = re.compile(
    r"\b(not (been )?shortlisted|not selected|not been selected|unfortunately|regret to|"
    r"not moving forward|decided to (move|go) forward with other|position (has been )?filled|"
    r"application (was |has been )?(rejected|declined|unsuccessful)|will not be (moving|"
    r"proceeding))\b",
    re.I,
)
_OFFER = re.compile(
    r"\b(you('ve| have) been (hired|selected)|offer letter|congratulations[^.]{0,60}\b(hired|"
    r"selected|offer)|you are selected|selected for the (internship|role|position))\b",
    re.I,
)
_SHORTLISTED = re.compile(
    r"\b(shortlisted|interview|assignment|assessment|next round|invited you|invitation to)\b",
    re.I,
)
_APPLIED = re.compile(
    r"\b(application (has been |was )?(submitted|sent|received|successful)|"
    r"you('ve| have)( successfully)? applied|successfully applied|applied (successfully|to|for)|"
    r"thank(s| you) for applying|your application (to|for|at))\b",
    re.I,
)


@dataclass
class PlatformMail:
    site: str
    subject: str
    text: str  # subject and the start of the body, as plain text
    received_at: datetime | None


def classify(subject: str, text: str) -> str | None:
    """applied | shortlisted | rejected | offer, or None for anything else (alerts, promos)."""
    if _DIGEST.search(subject):
        return None
    both = f"{subject}\n{text}"
    if _REJECTED.search(both):
        return "rejected"
    if _OFFER.search(both):
        return "offer"
    if _SHORTLISTED.search(subject) or (_SHORTLISTED.search(text) and _APPLIED.search(both)):
        return "shortlisted"
    if _APPLIED.search(both):
        return "applied"
    return None


def _site(sender: str) -> str | None:
    low = sender.lower()
    for domain, name in PLATFORMS.items():
        if re.search(rf"[@.]{re.escape(domain)}\b", low):
            return name
    return None


def to_text(msg: Message) -> str:
    """The plain text of an email: its text part, or its HTML part with the tags removed."""
    plain, markup = "", ""
    for part in msg.walk() if msg.is_multipart() else [msg]:
        kind = part.get_content_type()
        if kind not in ("text/plain", "text/html"):
            continue
        payload = part.get_payload(decode=True)
        if not isinstance(payload, bytes):
            continue
        body = payload.decode(part.get_content_charset() or "utf-8", "replace")
        if kind == "text/plain" and not plain:
            plain = body
        elif kind == "text/html" and not markup:
            markup = body
    if not plain and markup:
        markup = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", markup)
        plain = html.unescape(re.sub(r"<[^>]+>", " ", markup))
    return re.sub(r"\s+", " ", plain).strip()[:TEXT_CHARS]


def fetch_platform_mail_blocking(config: ImapConfig, since: datetime) -> list[PlatformMail]:
    """Emails from the job sites above that arrived since `since`. Read-only."""
    conn = imaplib.IMAP4_SSL(config.host, config.port, timeout=TIMEOUT)
    try:
        conn.login(config.username, config.password)
        conn.select("INBOX", readonly=True)
        day = (since - timedelta(days=1)).strftime("%d-%b-%Y")
        uids: set[bytes] = set()
        for domain in PLATFORMS:
            status, data = conn.uid("SEARCH", f'SINCE {day} FROM "{domain}"')
            if status == "OK" and data and data[0]:
                uids.update(data[0].split())
        newest = sorted(uids, key=int)[-MAX_MESSAGES:]
        mails: list[PlatformMail] = []
        for uid in newest:
            status, rows = conn.uid("FETCH", uid.decode(), f"(BODY.PEEK[]<0.{PEEK_BYTES}>)")
            raw = next((r[1] for r in rows or [] if isinstance(r, tuple)), None)
            if status != "OK" or not isinstance(raw, bytes):
                continue
            msg = email.message_from_bytes(raw)
            site = _site(msg.get("From", ""))
            if site is None:
                continue
            try:
                received = parsedate_to_datetime(msg.get("Date", ""))
            except (TypeError, ValueError):
                received = None
            subject = str(make_header(decode_header(msg.get("Subject", ""))))
            mails.append(PlatformMail(site, subject, to_text(msg), received))
        return mails
    finally:
        with contextlib.suppress(imaplib.IMAP4.error, OSError):
            conn.logout()


PlatformFetcher = Callable[[ImapConfig, datetime], list[PlatformMail]]
_fetcher: PlatformFetcher = fetch_platform_mail_blocking


def set_platform_fetcher(fetcher: PlatformFetcher | None) -> None:
    """Tests swap in a fake inbox."""
    global _fetcher
    _fetcher = fetcher or fetch_platform_mail_blocking


async def fetch_platform_mail(config: ImapConfig, since: datetime) -> list[PlatformMail]:
    import asyncio

    from app.services.mail.imap import check_host

    await check_host(config.host)
    return await asyncio.to_thread(_fetcher, config, since)
