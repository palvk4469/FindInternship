"""AtCoder: the public profile page for ratings (robots.txt allows /users/<name>, not the history
pages), and the community AtCoder Problems API (kenkoooo.com) for solved problems, read
incrementally and at least a second apart, as its README asks."""

import html
import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote

from app.models import CodingProfile
from app.services.coding import Stats
from app.sources.fetch import HttpFetcher, SourceError

PROFILE = "https://atcoder.jp/users/{handle}"
PROBLEMS_API = "https://kenkoooo.com/atcoder/atcoder-api/v3"
PAGE = 500  # the API's page size
MAX_PAGES = 20
HANDLE = re.compile(r"^[A-Za-z0-9_]{3,16}$")
_TAGS = re.compile(r"<[^>]+>")


def _cell(page: str, label: str) -> str:
    m = re.search(rf"<th[^>]*>\s*{label}\b.*?</th>\s*<td[^>]*>(.*?)</td>", page, re.S | re.I)
    return " ".join(html.unescape(_TAGS.sub(" ", m.group(1))).split()) if m else ""


def _int(text: str) -> int | None:
    m = re.search(r"\d+", text.replace(",", ""))
    return int(m.group(0)) if m else None


def parse_profile(page: str) -> Stats:
    last = _cell(page, "Last Competed")
    competed = None
    if re.fullmatch(r"\d{4}/\d{2}/\d{2}", last):
        competed = datetime.strptime(last, "%Y/%m/%d").replace(tzinfo=UTC)
    return Stats(
        rating=_int(_cell(page, "Rating")),
        max_rating=_int(_cell(page, "Highest Rating")),
        rank=_cell(page, "Rank").split(" ")[0],
        contests=_int(_cell(page, "Rated Matches")) or 0,
        last_contest_at=competed,
        affiliation=_cell(page, "Affiliation"),
    )


def contest_kind(problem_id: str) -> str:
    prefix = problem_id[:3].lower()
    return {"abc": "ABC", "arc": "ARC", "agc": "AGC"}.get(prefix, "Other")


def fold(profile: CodingProfile, submissions: list[dict[str, Any]], now: datetime) -> Stats:
    """Add newly seen accepted submissions to what the profile already knew."""
    solved = set(profile.solved_ids or [])
    activity: Counter[str] = Counter({k: int(v) for k, v in (profile.activity or {}).items()})
    since = (now - timedelta(days=365)).date().isoformat()
    cursor = profile.cursor
    for sub in submissions:
        cursor = max(cursor, int(sub.get("epoch_second", 0)) + 1)
        if sub.get("result") != "AC":
            continue
        solved.add(str(sub.get("problem_id", "")))
        day = datetime.fromtimestamp(int(sub["epoch_second"]), UTC).date().isoformat()
        if day >= since:
            activity[day] += 1
    by = Counter(contest_kind(p) for p in solved)
    return Stats(
        solved_ids=sorted(solved), cursor=cursor, solved_by=dict(by),
        activity={d: n for d, n in activity.items() if d >= since}, solved_total=len(solved),
    )  # fmt: skip


async def read_profile(fetcher: HttpFetcher, handle: str) -> Stats:
    if not HANDLE.match(handle):
        raise SourceError("AtCoder usernames are 3–16 letters, digits or underscores.")
    try:
        page = await fetcher.get_html(PROFILE.format(handle=handle))
    except SourceError as exc:
        if "404" in str(exc):
            raise SourceError("AtCoder doesn't know that username.") from exc
        raise
    return parse_profile(page)


async def fetch(fetcher: HttpFetcher, profile: CodingProfile, now: datetime) -> Stats:
    stats = await read_profile(fetcher, profile.handle)
    submissions: list[dict[str, Any]] = []
    since = profile.cursor
    for _ in range(MAX_PAGES):
        page = await fetcher.get_json(
            f"{PROBLEMS_API}/user/submissions?user={quote(profile.handle)}&from_second={since}"
        )
        if not isinstance(page, list) or not page:
            break
        submissions += page
        since = max(int(s.get("epoch_second", 0)) for s in page) + 1
        if len(page) < PAGE:
            break
    folded = fold(profile, submissions, now)
    stats.solved_ids, stats.cursor = folded.solved_ids, folded.cursor
    stats.solved_by, stats.solved_total = folded.solved_by, folded.solved_total
    stats.activity = folded.activity
    return stats
