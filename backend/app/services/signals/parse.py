"""Turning news headlines and "Who is hiring?" posts into company signals. Rules only.

The headline rules aim for precision over recall: a headline is used only when the company name
can be read off it with confidence ("Fintech startup Jupiter raises $20 Mn …"). Investor funds,
results, stake sales and roundups are skipped.
"""

import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

from app.sources.normalize import parse_datetime

_FUNDING_VERB = re.compile(
    r"\s(raises|raised|secures|secured|bags|bagged|nets|netted|lands|closes|gets|snags|"
    r"picks up|scores)\s",
    re.I,
)
_FUNDING_OBJECT = re.compile(
    r"(\$|₹|rs\.?\s?|inr\s?|€|£)\s?\d|\b(pre-seed|seed|series [a-f]|funding|round|backing|"
    r"investment)\b",
    re.I,
)
_SKIP = re.compile(
    r"\b(new|maiden|debut|first|second|third|venture|growth)\s+fund\b|\bfor\b.*\bstartups\b|"
    r"\bipo\b|\bdebt\b|\bloss\b|\brevenue\b|\bprofit\b|\bstake\b|\bthis week\b",
    re.I,
)
_INVESTOR_NAME = re.compile(r"\b(capital|ventures|partners|vc|fund|investments|holdings)$", re.I)
AMOUNT = re.compile(
    r"(?:\$|₹|rs\.?\s?|inr\s?|€|£)\s?[\d.,]+\s?(?:mn|million|bn|billion|cr|crore|lakh|k|m|b)?\b",
    re.I,
)
# Words that describe a company in a headline ("Bengaluru-based fintech startup Jupiter").
_DESCRIPTORS = {
    "startup", "platform", "maker", "firm", "company", "unicorn", "provider", "app", "brand",
    "player", "fintech", "edtech", "healthtech", "agritech", "proptech", "insurtech", "saas",
    "d2c", "marketplace",
}  # fmt: skip
_MAX_NAME_WORDS = 4


@dataclass
class FeedItem:
    title: str
    url: str
    published_at: datetime | None


@dataclass
class Signal:
    company: str
    kind: str
    title: str
    url: str
    source: str
    published_at: datetime
    amount: str = ""
    details: dict[str, Any] = field(default_factory=dict)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_feed(xml_text: str) -> list[FeedItem]:
    """Items of an RSS 2.0 or Atom feed. Raises ValueError on XML that can't be read."""
    head = xml_text[:4000]
    if "<!DOCTYPE" in head or "<!ENTITY" in head:
        # Feeds don't need them, and refusing them rules out entity-expansion attacks.
        raise ValueError("Not a feed: declarations aren't accepted")
    try:
        root = ET.fromstring(xml_text.encode())  # noqa: S314 (no DTD or entities, see above)
    except ET.ParseError as exc:
        raise ValueError(f"Not a feed: {exc}") from exc
    items: list[FeedItem] = []
    for node in root.iter():
        if _local(node.tag) not in ("item", "entry"):
            continue
        title = url = date = ""
        for child in node:
            name = _local(child.tag)
            if name == "title":
                title = " ".join((child.text or "").split())
            elif name == "link":
                url = (child.text or "").strip() or child.get("href", "")
            elif name in ("pubDate", "published", "updated") and not date:
                date = (child.text or "").strip()
        if title and url.startswith(("http://", "https://")):
            items.append(FeedItem(html.unescape(title), url, _date(date)))
    return items


def _date(value: str) -> datetime | None:
    if not value:
        return None
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return parse_datetime(value)
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def _clean_word(word: str) -> str:
    return word.strip(",.:;!?\"“”‘’'()[]").lower()


def company_from_subject(subject: str) -> str:
    """The company name at the end of a headline's subject, or "" when unsure."""
    subject = re.split(r"\s[—–|:]\s|:\s", subject)[-1].strip()
    words = subject.split()
    start = 0
    for i, word in enumerate(words):
        cleaned = _clean_word(word)
        if (
            cleaned in _DESCRIPTORS
            or cleaned.endswith(("-based", "-backed", "-led"))
            or word.endswith(("’s", "'s"))
        ):
            start = i + 1
    name_words = words[start:]
    if not name_words or len(name_words) > _MAX_NAME_WORDS:
        return ""
    name = " ".join(name_words).strip(",.:;\"“”‘’'")
    first = name[:1]
    if not (first.isupper() or first.isdigit()) or name.lower().endswith("startups"):
        return ""
    if _INVESTOR_NAME.search(name):
        return ""
    return name


def funding_signal(item: FeedItem, source: str, now: datetime) -> Signal | None:
    title = item.title
    verb = _FUNDING_VERB.search(f" {title} ")
    if not verb or _SKIP.search(title):
        return None
    after = title[verb.end() - 1 :]
    if not _FUNDING_OBJECT.search(after):
        return None
    company = company_from_subject(title[: verb.start()])
    if not company:
        return None
    amount = AMOUNT.search(after)
    return Signal(
        company=company,
        kind="funding",
        title=title[:500],
        url=item.url[:1000],
        source=source,
        published_at=item.published_at or now,
        amount=" ".join(amount.group(0).split())[:60] if amount else "",
    )


# --- Hacker News "Who is hiring?" -------------------------------------------------------------

_TAG = re.compile(r"<[^>]+>")
_URL = re.compile(r"\(?\s*https?://\S+\s*\)?")
_STUDENT = re.compile(r"\b(intern|interns|internships?|new grads?|graduate|junior|entry[- ]level|"
                      r"co-?ops?)\b", re.I)  # fmt: skip
_REMOTE_OPEN = re.compile(r"remote\s*\(?\s*(worldwide|anywhere|global|india|apac|asia)", re.I)
_INDIA = re.compile(r"\b(india|bengaluru|bangalore|mumbai|delhi|gurugram|gurgaon|hyderabad|pune|"
                    r"chennai|noida)\b", re.I)  # fmt: skip


def hn_text(raw_html: str) -> str:
    text = re.sub(r"<p>", "\n", raw_html or "")
    return html.unescape(_TAG.sub("", text)).strip()


def hn_signal(post: dict[str, Any], now: datetime) -> Signal | None:
    """A "Who is hiring?" post worth showing to students: internships or junior roles, roles in
    India, or remote roles open worldwide. Posts start "Company | Role | Location | …"."""
    text = hn_text(post.get("text") or "")
    if not text or not post.get("id"):
        return None
    first_line = text.split("\n", 1)[0]
    parts = [p.strip() for p in first_line.split("|")]
    company = " ".join(_URL.sub(" ", parts[0]).split())
    company = re.sub(r"\s*[(\[].*$", "", company).strip(" -–—()[]")  # "Acme (YC S18, …)"
    if len(parts) < 2 or not company or len(company) > 80:
        return None
    student = bool(_STUDENT.search(first_line))
    india = bool(_INDIA.search(first_line))
    remote_open = bool(_REMOTE_OPEN.search(first_line))
    if not (student or india or remote_open):
        return None
    published = parse_datetime(post.get("created_at")) or now
    return Signal(
        company=company[:200],
        kind="hiring",
        title=" | ".join(parts[:5])[:500],
        url=f"https://news.ycombinator.com/item?id={post['id']}",
        source="hn",
        published_at=published,
        details={"student": student, "india": india, "remote": remote_open, "text": text[:3000]},
    )
