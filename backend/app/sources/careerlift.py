"""Careerlift (carrerlift.in): curated internships and fresher jobs in India.

The listing page embeds job cards in its Next.js payload; each job page has schema.org
`JobPosting` JSON-LD plus the actual apply link (often a recruiter's email). We fetch job
pages only for listings we haven't seen, so a run costs one request plus one per new job.
robots.txt allows this (only /global/ is disallowed for general bots).

Paused since 2026-12-07: Careerlift's terms of use don't allow reusing its listings. The source
stays off unless an admin turns it on (for instance, after Careerlift gives permission).
"""

import contextlib
import json
import re
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any
from urllib.parse import urlsplit

from selectolax.lexbor import LexborHTMLParser

from app.sources.base import HarvestContext, RawJob, Source
from app.sources.fetch import BlockedError, SourceError
from app.sources.normalize import parse_datetime, parse_deadline, text_from_html

BASE = "https://www.carrerlift.in"
_PUSH = re.compile(r"self\.__next_f\.push\(\[1,(\".*?\")\]\)", re.S)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_IGNORED_LINK_HOSTS = ("carrerlift.in", "googletagmanager.com", "google-analytics.com",
                       "fonts.googleapis.com", "fonts.gstatic.com")  # fmt: skip
_SHARE_LINK = re.compile(r"wa\.me/\?text|linkedin\.com/shar|twitter\.com/intent|x\.com/intent|"
                         r"facebook\.com/shar|t\.me/share", re.I)  # fmt: skip
_TYPES = {"INTERN": "internship", "FULL_TIME": "full_time", "PART_TIME": "part_time",
          "CONTRACTOR": "contract", "TEMPORARY": "contract"}  # fmt: skip


def _flight_payload(html: str) -> str:
    """Concatenate the React Server Components chunks embedded in a Next.js page."""
    return "".join(json.loads(chunk) for chunk in _PUSH.findall(html))


def _objects_with(text: str, start_key: str) -> list[dict[str, Any]]:
    """Every JSON object in `text` that begins with `{"<start_key>":`."""
    out = []
    pattern = re.compile("\\{" + re.escape(f'"{start_key}":'))
    for m in pattern.finditer(text):
        depth, in_str, esc = 0, False, False
        for j in range(m.start(), len(text)):
            ch = text[j]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    with contextlib.suppress(ValueError):
                        out.append(json.loads(text[m.start() : j + 1]))
                    break
    return out


# A job card's first key has changed before ("slug", then "dedupe_key"), so try each.
_CARD_FIRST_KEYS = ("slug", "dedupe_key", "job_hash")


def parse_listing(html: str) -> list[dict[str, Any]]:
    payload = _flight_payload(html)
    seen: dict[str, dict[str, Any]] = {}
    for key in _CARD_FIRST_KEYS:
        for obj in _objects_with(payload, key):
            slug = obj.get("slug")
            if isinstance(slug, str) and "role" in obj and "company" in obj and slug not in seen:
                seen[slug] = obj
    return list(seen.values())


def _job_posting(tree: LexborHTMLParser) -> dict[str, Any] | None:
    for node in tree.css('script[type="application/ld+json"]'):
        try:
            data = json.loads(node.text())
        except ValueError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                return item
    return None


def find_apply_url(tree: LexborHTMLParser, description: str) -> str:
    for a in tree.css("a[href]"):
        href = a.attributes.get("href") or ""
        if href.startswith("mailto:"):
            if not href.lower().endswith("@carrerlift.in"):
                return href.split("?")[0]
        elif href.startswith("http"):
            host = urlsplit(href).netloc.lower()
            if not any(h in host for h in _IGNORED_LINK_HOSTS) and not _SHARE_LINK.search(href):
                return href
    emails = [e for e in _EMAIL.findall(description) if not e.endswith("carrerlift.in")]
    return f"mailto:{emails[0]}" if emails else ""


def parse_detail(slug: str, html: str, card: dict[str, Any]) -> RawJob | None:
    tree = LexborHTMLParser(html)
    posting = _job_posting(tree)
    if posting is None:
        return None
    description = text_from_html(posting.get("description", ""))
    url = f"{BASE}/jobs/{slug}"
    salary = (posting.get("baseSalary") or {}).get("value") or {}
    stipend_min = stipend_max = None
    if (posting.get("baseSalary") or {}).get("currency") == "INR" and salary:
        unit = (salary.get("unitText") or "MONTH").upper()
        factor = {"MONTH": 1, "YEAR": 1 / 12, "WEEK": 4.33}.get(unit)
        lo = salary.get("minValue", salary.get("value"))
        hi = salary.get("maxValue", salary.get("value"))
        if factor and isinstance(lo, int | float) and isinstance(hi, int | float):
            stipend_min, stipend_max = int(lo * factor), int(hi * factor)
    remote = posting.get("jobLocationType") == "TELECOMMUTE"
    return RawJob(
        external_id=slug,
        url=url,
        apply_url=find_apply_url(tree, description) or url,
        company=(posting.get("hiringOrganization") or {}).get("name") or card.get("company", ""),
        role=posting.get("title") or card.get("role", ""),
        location=card.get("location", "") or ("Remote" if remote else ""),
        workplace="remote" if remote else "",
        job_type=_TYPES.get(str(posting.get("employmentType", "")).upper(), ""),
        job_type_hint=card.get("job_type", ""),
        stipend_text=card.get("stipend", ""),
        stipend_min=stipend_min,
        stipend_max=stipend_max,
        description=description,
        posted_at=parse_datetime(posting.get("datePosted")),
        deadline=parse_deadline(posting.get("validThrough")),
    )


class Careerlift(Source):
    name = "careerlift"
    display_name = "Careerlift"
    homepage = BASE
    apply_capability = "prepare"
    complete_listing = False
    run_every = timedelta(hours=12)
    min_interval = 3.0
    terms_note = (
        "Paused: Careerlift's terms of use don't allow reusing its listings. Off unless an admin "
        "turns it on, for instance with Careerlift's permission."
    )
    enabled_by_default = False

    async def discover(self, ctx: HarvestContext) -> AsyncIterator[RawJob]:
        cards = parse_listing(await ctx.fetcher.get_html(f"{BASE}/jobs"))
        if not cards:
            raise SourceError("No jobs found on the listing page; its layout may have changed.")
        details = 0
        for card in cards:
            slug = card["slug"]
            url = f"{BASE}/jobs/{slug}"
            if slug in ctx.known_ids or details >= ctx.max_details:
                yield RawJob(external_id=slug, url=url, company=card["company"],
                             role=card["role"], touch_only=True)  # fmt: skip
                continue
            details += 1
            try:
                job = parse_detail(slug, await ctx.fetcher.get_html(url), card)
            except BlockedError:
                raise
            except SourceError:
                continue
            if job:
                yield job
