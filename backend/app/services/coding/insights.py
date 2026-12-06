"""What to practise next, from the stats alone: weak interview topics, the week's progress against
the student's goal, the streak, and resume lines built only from synced numbers."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from urllib.parse import quote

from app.models import CodingProfile
from app.services.coding import NAMES


@dataclass(frozen=True)
class Topic:
    key: str
    label: str
    codeforces: tuple[str, ...]
    leetcode: tuple[str, ...]
    cf_tag: str  # the Codeforces problemset filter to practise with
    lc_slug: str  # leetcode.com/problem-list/<slug>/


TOPICS = (
    Topic("arrays", "Arrays & sorting", ("implementation", "sortings", "brute force"),
          ("Array", "Sorting", "Prefix Sum"), "sortings", "array"),
    Topic("strings", "Strings", ("strings",), ("String", "String Matching"), "strings", "string"),
    Topic("hashing", "Hashing", ("hashing",), ("Hash Table", "Counting"), "hashing", "hash-table"),
    Topic("two_pointers", "Two pointers & sliding window", ("two pointers",),
          ("Two Pointers", "Sliding Window"), "two pointers", "two-pointers"),
    Topic("binary_search", "Binary search", ("binary search",), ("Binary Search",),
          "binary search", "binary-search"),
    Topic("greedy", "Greedy", ("greedy",), ("Greedy",), "greedy", "greedy"),
    Topic("dp", "Dynamic programming", ("dp",), ("Dynamic Programming", "Memoization"), "dp",
          "dynamic-programming"),
    Topic("graphs", "Graphs", ("graphs", "dfs and similar", "shortest paths", "dsu"),
          ("Graph", "Depth-First Search", "Breadth-First Search", "Union Find"), "graphs", "graph"),
    Topic("trees", "Trees", ("trees",), ("Tree", "Binary Tree", "Binary Search Tree"), "trees",
          "tree"),
    Topic("stacks", "Stacks, queues & heaps", ("data structures",),
          ("Stack", "Queue", "Monotonic Stack", "Heap (Priority Queue)"), "data structures",
          "stack"),
    Topic("math", "Math", ("math", "number theory", "combinatorics"), ("Math", "Number Theory"),
          "math", "math"),
)  # fmt: skip
WEAK = 3


def _days(profiles: list[CodingProfile]) -> dict[str, int]:
    out: dict[str, int] = {}
    for p in profiles:
        for day, n in (p.activity or {}).items():
            out[day] = out.get(day, 0) + int(n)
    return out


def streak(days: dict[str, int], today: date) -> int:
    """Days in a row with an accepted solution, ending today or yesterday."""
    day = today if days.get(today.isoformat()) else today - timedelta(days=1)
    n = 0
    while days.get(day.isoformat()):
        n, day = n + 1, day - timedelta(days=1)
    return n


def practice_band(rating: int | None) -> tuple[int, int]:
    low = max(800, round(((rating or 1000) + 100) / 100) * 100)
    return low, low + 200


def topics(profiles: list[CodingProfile]) -> list[dict[str, Any]]:
    """Every core topic with how many problems were solved in it, weakest first."""
    cf = next((p for p in profiles if p.platform == "codeforces"), None)
    lc = next((p for p in profiles if p.platform == "leetcode"), None)
    low, high = practice_band(cf.rating if cf else None)
    out: list[dict[str, Any]] = []
    for t in TOPICS:
        cf_n = sum(int((cf.tags or {}).get(tag, 0)) for tag in t.codeforces) if cf else 0
        lc_n = sum(int((lc.tags or {}).get(tag, 0)) for tag in t.leetcode) if lc else 0
        links = [
            {
                "label": f"LeetCode {t.label.lower()} list",
                "url": f"https://leetcode.com/problem-list/{t.lc_slug}/",
            }
        ]
        if cf or not lc:
            links.insert(
                0,
                {
                    "label": f"Codeforces {t.cf_tag}, rated {low}–{high}",
                    "url": "https://codeforces.com/problemset?tags="
                    + quote(f"{t.cf_tag},{low}-{high}", safe=","),
                },
            )
        out.append({"key": t.key, "label": t.label, "solved": cf_n + lc_n, "links": links})
    out.sort(key=lambda x: int(x["solved"]))
    for i, row in enumerate(out):
        row["weak"] = i < WEAK and any(p.platform != "atcoder" for p in profiles)
    return out  # fmt: skip


def summary(profiles: list[CodingProfile], goal: int | None, today: date) -> dict[str, Any]:
    days = _days(profiles)
    week = sum(days.get((today - timedelta(days=i)).isoformat(), 0) for i in range(7))
    last_year = [(today - timedelta(days=i)).isoformat() for i in range(364, -1, -1)]
    return {
        "this_week": week,
        "goal": goal,
        "streak": streak(days, today),
        "active_days": sum(1 for d in last_year if days.get(d)),
        "calendar": [{"day": d, "count": days.get(d, 0)} for d in last_year],
        "topics": topics([p for p in profiles if p.platform != "atcoder"]) if profiles else [],
    }


def resume_line(p: CodingProfile) -> str:
    """One achievement line, using only numbers the platform reported."""
    name = NAMES[p.platform]
    solved = f"{p.solved_total} problems solved" if p.solved_total else ""
    if p.platform == "codeforces" and p.max_rating:
        title = f"{name} {p.rank.title()}" if p.rank else f"{name} rated {p.rating}"
        return ", ".join(x for x in (f"{title} (max rating {p.max_rating})", solved) if x)
    if p.platform == "atcoder" and p.max_rating:
        return ", ".join(x for x in (f"{name} rating {p.rating} (highest {p.max_rating})",
                                     solved) if x)  # fmt: skip
    if p.platform == "leetcode":
        parts = [f"{p.solved_by.get(k)} {k.lower()}" for k in ("Easy", "Medium", "Hard")
                 if p.solved_by.get(k)]  # fmt: skip
        line = f"Solved {p.solved_total} LeetCode problems"
        line += f" ({', '.join(parts)})" if parts else ""
        if p.rating:
            line += f"; contest rating {p.rating}" + (f", {p.rank.lower()}" if p.rank else "")
        return line
    return f"Solved {p.solved_total} problems on {name}"
