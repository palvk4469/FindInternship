"""Competitive-programming practice: handles, stats read from each platform, and insights.

Codeforces has an official API. AtCoder's profile pages (robots.txt allows them) give the rating;
the community AtCoder Problems API gives solved problems. LeetCode has no public API: stats come
from the student's own signed-in browser through the extension, or, only if the server operator
turns it on, from LeetCode's unofficial GraphQL API (see `leetcode.py`).
"""

from dataclasses import dataclass, field
from datetime import datetime

PROFILE_URLS = {
    "codeforces": "https://codeforces.com/profile/{handle}",
    "atcoder": "https://atcoder.jp/users/{handle}",
    "leetcode": "https://leetcode.com/u/{handle}/",
}
NAMES = {"codeforces": "Codeforces", "atcoder": "AtCoder", "leetcode": "LeetCode"}


@dataclass
class Stats:
    """What one sync read. `activity` replaces the stored days unless `merge_activity`."""

    handle: str = ""
    rating: int | None = None
    max_rating: int | None = None
    rank: str = ""
    solved_total: int = 0
    solved_by: dict[str, int] = field(default_factory=dict)
    tags: dict[str, int] = field(default_factory=dict)
    contests: int = 0
    last_contest_at: datetime | None = None
    activity: dict[str, int] = field(default_factory=dict)
    merge_activity: bool = False
    solved_ids: list[str] | None = None
    cursor: int | None = None
    affiliation: str = ""


def profile_url(platform: str, handle: str) -> str:
    return PROFILE_URLS[platform].format(handle=handle)
