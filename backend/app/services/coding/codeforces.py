"""Codeforces official API: https://codeforces.com/apiHelp (at most one call every 2 seconds)."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote

from app.services.coding import Stats
from app.sources.fetch import HttpFetcher, SourceError

API = "https://codeforces.com/api"
MIN_INTERVAL = 2.0
MAX_SUBMISSIONS = 10_000
VERIFY_PROBLEM = (4, "A")  # "Watermelon": the problem Codeforces tools use to prove a handle


def _bucket(rating: int | None) -> str:
    if not rating:
        return "Unrated"
    if rating < 1200:
        return "800-1199"
    if rating < 1600:
        return "1200-1599"
    if rating < 2000:
        return "1600-1999"
    return "2000+"


async def _call(fetcher: HttpFetcher, method: str) -> Any:
    try:
        data = await fetcher.get_json(f"{API}/{method}")
    except SourceError as exc:
        if "400" in str(exc) or "Not found" in str(exc):
            raise SourceError("Codeforces doesn't know that handle.") from exc
        raise
    if not isinstance(data, dict) or data.get("status") != "OK":
        comment = str(data.get("comment", "")) if isinstance(data, dict) else ""
        raise SourceError(f"Codeforces said: {comment or 'no answer'}"[:300])
    return data["result"]


def parse(info: dict[str, Any], history: list[Any], submissions: list[Any],
          now: datetime) -> Stats:  # fmt: skip
    solved: dict[tuple[Any, str], dict[str, Any]] = {}
    activity: Counter[str] = Counter()
    since = now - timedelta(days=365)
    for sub in submissions:
        if sub.get("verdict") != "OK":
            continue
        problem = sub.get("problem") or {}
        key = (problem.get("contestId") or problem.get("problemsetName"), problem.get("index", ""))
        solved.setdefault(key, problem)
        at = datetime.fromtimestamp(int(sub.get("creationTimeSeconds", 0)), UTC)
        if at >= since:
            activity[at.date().isoformat()] += 1
    tags: Counter[str] = Counter(t for p in solved.values() for t in p.get("tags") or [])
    by: Counter[str] = Counter(_bucket(p.get("rating")) for p in solved.values())
    last = max((int(h.get("ratingUpdateTimeSeconds", 0)) for h in history), default=0)
    return Stats(
        handle=str(info.get("handle", "")),
        rating=info.get("rating"),
        max_rating=info.get("maxRating"),
        rank=str(info.get("rank", "")),
        solved_total=len(solved),
        solved_by=dict(by),
        tags=dict(tags),
        contests=len(history),
        last_contest_at=datetime.fromtimestamp(last, UTC) if last else None,
        activity=dict(activity),
    )


async def fetch(fetcher: HttpFetcher, handle: str, now: datetime) -> Stats:
    h = quote(handle)
    (info,) = await _call(fetcher, f"user.info?handles={h}")
    history = await _call(fetcher, f"user.rating?handle={h}")
    submissions = await _call(fetcher, f"user.status?handle={h}&from=1&count={MAX_SUBMISSIONS}")
    return parse(info, history, submissions, now)


async def proved(fetcher: HttpFetcher, handle: str, since: datetime) -> bool:
    """A compilation error on problem 4A submitted after `since` proves the handle is theirs."""
    subs = await _call(fetcher, f"user.status?handle={quote(handle)}&from=1&count=30")
    contest, index = VERIFY_PROBLEM
    return any(
        s.get("verdict") == "COMPILATION_ERROR"
        and (s.get("problem") or {}).get("contestId") == contest
        and (s.get("problem") or {}).get("index") == index
        and int(s.get("creationTimeSeconds", 0)) >= since.timestamp()
        for s in subs
    )


async def upcoming_contests(fetcher: HttpFetcher, now: datetime) -> list[dict[str, Any]]:
    contests = await _call(fetcher, "contest.list?gym=false")
    out = []
    for c in contests:
        if c.get("phase") != "BEFORE" or not c.get("startTimeSeconds"):
            continue
        out.append({
            "platform": "codeforces", "name": c.get("name", ""),
            "start": datetime.fromtimestamp(int(c["startTimeSeconds"]), UTC),
            "duration_minutes": int(c.get("durationSeconds", 0)) // 60,
            "url": f"https://codeforces.com/contests/{c.get('id')}",
        })  # fmt: skip
    return sorted(out, key=lambda c: c["start"])[:6]
