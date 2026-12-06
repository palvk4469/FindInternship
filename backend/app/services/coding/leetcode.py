"""LeetCode has no public API. Its website uses a GraphQL endpoint that robots.txt disallows, so:

- By default the student's browser extension, on leetcode.com and signed in, asks that endpoint for
  the student's own stats with their own session and sends them here. That's the student reading
  their own data, not crawling, and being signed in proves the account is theirs.
- A server operator may turn on `LEETCODE_SERVER_SYNC` to read public profiles daily instead. It's
  off by default, unofficial, and may stop working or be blocked at any time.
"""

import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field

from app.services.coding import Stats
from app.sources.fetch import HttpFetcher, SourceError

GRAPHQL = "https://leetcode.com/graphql"
# The same query the extension sends (extension/leetcode.js); keep the two in step.
QUERY = """query findinternStats($username: String!) {
  matchedUser(username: $username) {
    username
    profile { ranking }
    submitStatsGlobal { acSubmissionNum { difficulty count } }
    tagProblemCounts {
      advanced { tagName problemsSolved }
      intermediate { tagName problemsSolved }
      fundamental { tagName problemsSolved }
    }
    userCalendar { submissionCalendar }
  }
  userContestRanking(username: $username) { rating attendedContestsCount topPercentage }
}"""


class ExtensionPayload(BaseModel):
    signed_in_as: str = Field(min_length=1, max_length=60)
    data: dict[str, Any]


def parse(data: dict[str, Any], now: datetime) -> Stats:
    user = data.get("matchedUser")
    if not isinstance(user, dict):
        raise SourceError("LeetCode doesn't know that username.")
    solved = {
        str(x.get("difficulty")): int(x.get("count") or 0)
        for x in (user.get("submitStatsGlobal") or {}).get("acSubmissionNum") or []
    }
    tags: Counter[str] = Counter()
    for level in (user.get("tagProblemCounts") or {}).values():
        for t in level or []:
            tags[str(t.get("tagName"))] += int(t.get("problemsSolved") or 0)
    calendar_raw = (user.get("userCalendar") or {}).get("submissionCalendar") or "{}"
    try:
        calendar = json.loads(calendar_raw) if isinstance(calendar_raw, str) else calendar_raw
    except ValueError:
        calendar = {}
    since = now - timedelta(days=365)
    activity: Counter[str] = Counter()
    for epoch, count in (calendar or {}).items():
        at = datetime.fromtimestamp(int(epoch), UTC)
        if at >= since:
            activity[at.date().isoformat()] += int(count)
    contest = data.get("userContestRanking") or {}
    rating = contest.get("rating")
    top = contest.get("topPercentage")
    return Stats(
        handle=str(user.get("username", "")),
        rating=round(rating) if rating else None,
        rank=f"Top {top:g}%" if top else "",
        solved_total=solved.get("All", 0),
        solved_by={k: v for k, v in solved.items() if k != "All"},
        tags={k: v for k, v in tags.items() if v},
        contests=int(contest.get("attendedContestsCount") or 0),
        activity=dict(activity),
    )


async def fetch(fetcher: HttpFetcher, handle: str, now: datetime) -> Stats:
    """Server-side read; only when LEETCODE_SERVER_SYNC is on (robots.txt disallows /graphql)."""
    data = await fetcher.post_json(
        GRAPHQL, {"query": QUERY, "variables": {"username": handle}}, check_robots=False
    )
    if not isinstance(data, dict) or not isinstance(data.get("data"), dict):
        raise SourceError("LeetCode didn't answer as expected.")
    return parse(data["data"], now)
