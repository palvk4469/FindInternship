"""Coding practice: stats read from each platform, proving a handle, insights, resume lines."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select

import app.api.coding
from app.db import SessionLocal
from app.models import CodingProfile, CodingSnapshot, Profile
from app.services.coding import atcoder, codeforces, insights, leetcode
from app.services.coding.sync import sync_due, sync_profile
from app.sources.fetch import HttpFetcher
from tests.sources_helpers import fixture
from tests.test_applications import setup

NOW = datetime.now(UTC)


def ts(days_ago: float) -> int:
    return int((NOW - timedelta(days=days_ago)).timestamp())


CF_INFO = {"handle": "Asha_V", "rating": 1450, "maxRating": 1520, "rank": "specialist"}
CF_HISTORY = [{"contestId": 1, "ratingUpdateTimeSeconds": ts(10)},
              {"contestId": 2, "ratingUpdateTimeSeconds": ts(3)}]  # fmt: skip


def cf_sub(contest: int, index: str, verdict: str, days_ago: float, rating: int | None = None,
           tags: list[str] | None = None) -> dict[str, Any]:  # fmt: skip
    return {"id": contest * 100 + ord(index[0]), "creationTimeSeconds": ts(days_ago),
            "verdict": verdict, "problem": {"contestId": contest, "index": index,
                                            "rating": rating, "tags": tags or []}}  # fmt: skip


CF_SUBS = [
    cf_sub(1, "A", "OK", 1, 800, ["implementation", "math"]),
    cf_sub(1, "A", "OK", 1, 800, ["implementation", "math"]),  # solved twice: counted once
    cf_sub(2, "B", "OK", 2, 1500, ["dp", "greedy"]),
    cf_sub(2, "C", "WRONG_ANSWER", 2, 1700, ["graphs"]),
    cf_sub(9, "D", "OK", 400, None, ["strings"]),  # over a year ago: not in the calendar
]
LC_DATA = {
    "matchedUser": {
        "username": "asha_v",
        "profile": {"ranking": 123456},
        "submitStatsGlobal": {"acSubmissionNum": [
            {"difficulty": "All", "count": 210}, {"difficulty": "Easy", "count": 120},
            {"difficulty": "Medium", "count": 80}, {"difficulty": "Hard", "count": 10}]},
        "tagProblemCounts": {
            "advanced": [{"tagName": "Dynamic Programming", "problemsSolved": 30}],
            "intermediate": [{"tagName": "Hash Table", "problemsSolved": 50},
                             {"tagName": "Graph", "problemsSolved": 4}],
            "fundamental": [{"tagName": "Array", "problemsSolved": 150}]},
        "userCalendar": {"submissionCalendar": json.dumps({str(ts(0)): 3, str(ts(1)): 2,
                                                           str(ts(500)): 9})},
    },
    "userContestRanking": {"rating": 1712.6, "attendedContestsCount": 8, "topPercentage": 14.2},
}  # fmt: skip


def routes(log: list[str] | None = None, *, subs: list[Any] | None = None):  # type: ignore[no-untyped-def]
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if log is not None:
            log.append(url)
        if url.endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nDisallow: /users/*/history/\n")
        if "codeforces.com/api/user.info" in url:
            if "nobody" in url:
                return httpx.Response(400, json={"status": "FAILED", "comment": "not found"})
            return httpx.Response(200, json={"status": "OK", "result": [CF_INFO]})
        if "codeforces.com/api/user.rating" in url:
            return httpx.Response(200, json={"status": "OK", "result": CF_HISTORY})
        if "codeforces.com/api/user.status" in url:
            return httpx.Response(200, json={"status": "OK", "result": subs or CF_SUBS})
        if "codeforces.com/api/contest.list" in url:
            return httpx.Response(200, json={"status": "OK", "result": [
                {"id": 2300, "name": "Codeforces Round 999 (Div. 2)", "phase": "BEFORE",
                 "startTimeSeconds": ts(-2), "durationSeconds": 7200},
                {"id": 2299, "name": "Old round", "phase": "FINISHED",
                 "startTimeSeconds": ts(5), "durationSeconds": 7200}]})  # fmt: skip
        if "atcoder.jp/users/" in url:
            return httpx.Response(200, text=fixture("atcoder/profile.html"))
        if "kenkoooo.com" in url and "from_second=0" in url:
            return httpx.Response(200, json=[
                {"id": 1, "epoch_second": ts(1), "problem_id": "abc300_a", "result": "AC"},
                {"id": 2, "epoch_second": ts(1), "problem_id": "abc300_b", "result": "WA"},
                {"id": 3, "epoch_second": ts(5), "problem_id": "arc150_b", "result": "AC"}])  # fmt: skip
        if "kenkoooo.com" in url:
            return httpx.Response(200, json=[])
        return httpx.Response(404, text="")

    return HttpFetcher(min_interval=0, max_retries=0, transport=httpx.MockTransport(handler))


def test_codeforces_parse() -> None:
    s = codeforces.parse(CF_INFO, CF_HISTORY, CF_SUBS, NOW)
    assert (s.rating, s.max_rating, s.rank, s.contests) == (1450, 1520, "specialist", 2)
    assert s.solved_total == 3 and s.solved_by == {"800-1199": 1, "1200-1599": 1, "Unrated": 1}
    assert s.tags["dp"] == 1 and "graphs" not in s.tags  # only solved problems count
    assert sum(s.activity.values()) == 3 and s.last_contest_at is not None


def test_atcoder_profile_and_incremental_fold() -> None:
    s = atcoder.parse_profile(fixture("atcoder/profile.html"))
    assert (s.rating, s.max_rating, s.contests, s.rank) == (1012, 1104, 23, "12,345th")
    assert "findintern-a1b2c3" in s.affiliation and s.last_contest_at is not None

    p = CodingProfile(platform="atcoder", handle="example_user", solved_ids=[], activity={},
                      cursor=0)  # fmt: skip
    first = atcoder.fold(p, [{"epoch_second": ts(1), "problem_id": "abc300_a", "result": "AC"},
                             {"epoch_second": ts(2), "problem_id": "agc001_c", "result": "WA"}],
                         NOW)  # fmt: skip
    assert first.solved_total == 1 and first.solved_by == {"ABC": 1} and first.cursor == ts(1) + 1
    p.solved_ids, p.activity, p.cursor = first.solved_ids, first.activity, first.cursor
    again = atcoder.fold(p, [{"epoch_second": ts(0), "problem_id": "abc300_a", "result": "AC"},
                             {"epoch_second": ts(0), "problem_id": "agc001_c", "result": "AC"}],
                         NOW)  # fmt: skip
    assert again.solved_total == 2 and again.solved_by == {"ABC": 1, "AGC": 1}
    assert sum(again.activity.values()) == 3


def test_leetcode_parse() -> None:
    s = leetcode.parse(LC_DATA, NOW)
    assert (s.handle, s.solved_total, s.rating, s.contests) == ("asha_v", 210, 1713, 8)
    assert s.solved_by == {"Easy": 120, "Medium": 80, "Hard": 10} and s.rank == "Top 14.2%"
    assert s.tags["Dynamic Programming"] == 30 and sum(s.activity.values()) == 5


def test_insights() -> None:
    today = NOW.date()
    days = {(today - timedelta(days=i)).isoformat(): 1 for i in (0, 1, 2, 4)}
    assert insights.streak(days, today) == 3
    days.pop(today.isoformat())
    assert insights.streak(days, today) == 2  # yesterday still counts
    assert insights.practice_band(1450) == (1600, 1800) and insights.practice_band(None) == (
        1100,
        1300,
    )

    cf = CodingProfile(platform="codeforces", rating=1450, max_rating=1520, rank="specialist",
                       solved_total=3, tags={"dp": 1, "greedy": 1}, activity={})  # fmt: skip
    lc = CodingProfile(platform="leetcode", rating=1713, rank="Top 14.2%", solved_total=210,
                       solved_by={"Easy": 120, "Medium": 80, "Hard": 10}, tags={"Array": 150},
                       activity={})  # fmt: skip
    assert insights.resume_line(cf) == "Codeforces Specialist (max rating 1520), 3 problems solved"
    assert insights.resume_line(lc) == (
        "Solved 210 LeetCode problems (120 easy, 80 medium, 10 hard); contest rating 1713, "
        "top 14.2%"
    )
    rows = insights.topics([cf, lc])
    weak = [r for r in rows if r["weak"]]
    assert len(weak) == 3 and all(r["solved"] == 0 for r in weak)
    assert rows[-1]["key"] == "arrays"
    assert "tags=sortings,1600-1800" in rows[-1]["links"][0]["url"]


class FakeFetcher:
    """Stands in for HttpFetcher inside the API module."""

    def __init__(self, **kw: object) -> None:
        self.inner = routes()

    async def __aenter__(self) -> HttpFetcher:
        return self.inner

    async def __aexit__(self, *exc: object) -> None:
        await self.inner.__aexit__(*exc)


async def _sync(platform: str) -> None:
    async with SessionLocal() as s, routes() as f:
        p = await s.scalar(select(CodingProfile).where(CodingProfile.platform == platform))
        assert p is not None
        await sync_profile(s, p, f, NOW)


async def test_codeforces_flow(
    user_client: AsyncClient, enqueued: list, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = user_client
    await setup(client)
    monkeypatch.setattr(app.api.coding, "HttpFetcher", FakeFetcher)
    resp = await client.put("/api/coding/codeforces", json={"handle": "asha_v"})
    assert resp.status_code == 200 and not resp.json()["verified"]
    assert enqueued[-1][0] == "sync_coding_profile"
    await _sync("codeforces")

    data = (await client.get("/api/coding")).json()
    (cf,) = data["profiles"]
    assert (cf["handle"], cf["rating"], cf["solved_total"]) == ("Asha_V", 1450, 3)
    assert cf["resume_line"].startswith("Codeforces Specialist") and len(cf["trend"]) == 1
    assert data["this_week"] == 3 and data["streak"] == 2 and len(data["calendar"]) == 365
    assert data["topics"][0]["weak"] is True

    # Stats become a resume fact only once the handle is proven.
    assert (await client.post("/api/coding/codeforces/fact")).status_code == 400
    start = (await client.post("/api/coding/codeforces/verify/start")).json()
    assert "4/A" in start["steps"][0]
    # No compilation error after the start yet.
    resp = await client.post("/api/coding/codeforces/verify/check")
    assert resp.status_code == 400 and "Not found yet" in resp.text

    async with SessionLocal() as s:  # pretend it began a minute before the submission
        p = await s.scalar(select(CodingProfile))
        assert p is not None
        p.verify_started_at = NOW - timedelta(minutes=1)
        await s.commit()
    CF_SUBS.append(cf_sub(4, "A", "COMPILATION_ERROR", 0))
    try:
        resp = await client.post("/api/coding/codeforces/verify/check")
    finally:
        CF_SUBS.pop()
    assert resp.status_code == 200 and resp.json()["verified"]

    fact = await client.post("/api/coding/codeforces/fact")
    assert fact.status_code == 200, fact.text
    async with SessionLocal() as s:
        profile = await s.get(Profile, (await client.get("/api/auth/me")).json()["id"])
        assert profile is not None and profile.facts_confirmed_at is None
        (line,) = [b for b in profile.facts["achievements"] if b["id"] == "cp-codeforces"]
        assert line["text"] == "Codeforces Specialist (max rating 1520), 3 problems solved"
        assert "https://codeforces.com/profile/Asha_V" in profile.links["other"]
    await client.post("/api/coding/codeforces/fact")  # again: replaced, not duplicated
    async with SessionLocal() as s:
        profile = await s.scalar(select(Profile))
        assert (
            profile and [b["id"] for b in profile.facts["achievements"]].count("cp-codeforces") == 1
        )

    assert (await client.put("/api/coding/goal", json={"weekly_solve_goal": 10})).status_code == 200
    assert (await client.get("/api/coding")).json()["goal"] == 10
    assert (await client.patch("/api/coding/codeforces", json={"target_rating": 1600})).json()[
        "target_rating"
    ] == 1600
    # A different handle must be proven again.
    resp = await client.put("/api/coding/codeforces", json={"handle": "someone_else"})
    assert resp.json()["verified"] is False
    assert (await client.post("/api/coding/codeforces/sync")).status_code == 200
    assert (await client.post("/api/coding/codeforces/sync")).status_code == 429
    assert (await client.delete("/api/coding/codeforces")).status_code == 204
    async with SessionLocal() as s:
        assert await s.scalar(select(CodingSnapshot)) is None  # removed with the profile

    contests = (await client.get("/api/coding/contests")).json()
    assert [c["name"] for c in contests] == ["Codeforces Round 999 (Div. 2)"]


async def test_atcoder_verified_by_affiliation(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = user_client
    monkeypatch.setattr(app.api.coding, "HttpFetcher", FakeFetcher)
    monkeypatch.setattr(app.api.coding.secrets, "token_hex", lambda n: "a1b2c3")
    await client.put("/api/coding/atcoder", json={"handle": "example_user"})
    await _sync("atcoder")
    (ac,) = (await client.get("/api/coding")).json()["profiles"]
    assert (ac["rating"], ac["max_rating"], ac["solved_total"]) == (1012, 1104, 2)
    assert ac["solved_by"] == {"ABC": 1, "ARC": 1}
    start = (await client.post("/api/coding/atcoder/verify/start")).json()
    assert start["code"] == "findintern-a1b2c3"
    resp = await client.post("/api/coding/atcoder/verify/check")
    assert resp.status_code == 200 and resp.json()["verified"]


async def test_leetcode_from_the_extension(user_client: AsyncClient) -> None:
    client = user_client
    token = (await client.post("/api/tokens", json={"name": "ext"})).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    wrong = await client.post("/api/extension/coding/leetcode", headers=auth,
                              json={"signed_in_as": "someone_else", "data": LC_DATA})  # fmt: skip
    assert wrong.status_code == 422
    ok = await client.post("/api/extension/coding/leetcode", headers=auth,
                           json={"signed_in_as": "Asha_V", "data": LC_DATA})  # fmt: skip
    assert ok.status_code == 200 and ok.json() == {"handle": "asha_v", "solved_total": 210}
    (lc,) = (await client.get("/api/coding")).json()["profiles"]
    assert lc["verified"] and lc["source"] == "extension" and lc["server_sync"] is False
    assert (await client.post("/api/coding/leetcode/sync")).status_code == 400
    assert (await client.post("/api/coding/leetcode/verify/start")).status_code == 400
    # Not without the token.
    assert (await client.post("/api/extension/coding/leetcode",
                              json={"signed_in_as": "x", "data": {}})).status_code == 401  # fmt: skip


async def test_daily_sync_skips_leetcode_and_records_errors(user_client: AsyncClient) -> None:
    client = user_client
    await client.put("/api/coding/codeforces", json={"handle": "nobody"})
    await client.put("/api/coding/leetcode", json={"handle": "asha_v"})
    log: list[str] = []
    async with SessionLocal() as s, routes(log) as f:
        assert await sync_due(s, NOW, fetcher=f) == 1
    assert not any("leetcode" in u for u in log)  # robots.txt disallows it; off by default
    async with SessionLocal() as s:
        cf = await s.scalar(select(CodingProfile).where(CodingProfile.platform == "codeforces"))
        assert cf and "doesn't know that handle" in cf.sync_error and cf.synced_at


def test_extension_sends_the_same_query() -> None:
    from pathlib import Path

    script = (Path(__file__).resolve().parents[2] / "extension" / "leetcode.js").read_text()
    assert f"const QUERY = `{leetcode.QUERY}`;" in script
