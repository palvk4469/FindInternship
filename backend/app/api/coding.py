"""Practice: link coding handles, prove they're yours, follow progress, add stats to the resume."""

import secrets
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.settings import get_user_settings
from app.deps import SessionDep, TokenUser, VerifiedUser
from app.models import CodingProfile, CodingSnapshot, Profile
from app.ratelimit import limit
from app.schemas.profile import Bullet, Links, ProfileFacts
from app.services.coding import NAMES, atcoder, codeforces, insights, leetcode, profile_url
from app.services.coding.sync import MANUAL_EVERY, apply, server_syncs
from app.services.resume.merge import ensure_ids
from app.sources.fetch import HttpFetcher, SourceError
from app.workers.queue import enqueue

router = APIRouter(tags=["practice"])

Platform = Literal["codeforces", "atcoder", "leetcode"]
VERIFY_WINDOW = timedelta(minutes=15)


class HandleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    handle: str = Field(min_length=1, max_length=60, pattern=r"^[A-Za-z0-9_.\-]+$")


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_rating: int | None = Field(default=None, ge=0, le=5000)


class GoalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weekly_solve_goal: int | None = Field(default=None, ge=1, le=200)


class TrendPoint(BaseModel):
    day: date
    rating: int | None
    solved_total: int


class CodingProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    platform: str
    handle: str
    url: str = ""
    verified: bool = False
    verify_code: str
    verify_started_at: datetime | None
    rating: int | None
    max_rating: int | None
    rank: str
    solved_total: int
    solved_by: dict[str, int]
    contests: int
    last_contest_at: datetime | None
    target_rating: int | None
    source: str
    synced_at: datetime | None
    sync_error: str
    server_sync: bool = True
    resume_line: str = ""
    trend: list[TrendPoint] = []


class PracticeOut(BaseModel):
    profiles: list[CodingProfileOut]
    this_week: int
    goal: int | None
    streak: int
    active_days: int
    calendar: list[dict[str, Any]]
    topics: list[dict[str, Any]]


class FactOut(BaseModel):
    text: str
    message: str


async def _profiles(session: SessionDep, user_id: uuid.UUID) -> list[CodingProfile]:
    rows = await session.scalars(select(CodingProfile).where(CodingProfile.user_id == user_id))
    return sorted(rows, key=lambda p: list(NAMES).index(p.platform))


async def _owned(session: SessionDep, user_id: uuid.UUID, platform: str) -> CodingProfile:
    row = await session.scalar(
        select(CodingProfile).where(CodingProfile.user_id == user_id,
                                    CodingProfile.platform == platform)
    )  # fmt: skip
    if row is None:
        raise HTTPException(404, f"Link your {NAMES.get(platform, platform)} handle first.")
    return row


async def _out(session: SessionDep, p: CodingProfile) -> CodingProfileOut:
    out = CodingProfileOut.model_validate(p)
    out.url = profile_url(p.platform, p.handle)
    out.verified = p.verified_at is not None
    out.server_sync = server_syncs(p.platform)
    out.resume_line = insights.resume_line(p) if p.synced_at and not p.sync_error else ""
    since = datetime.now(UTC).date() - timedelta(days=180)
    snaps = await session.scalars(
        select(CodingSnapshot).where(CodingSnapshot.profile_id == p.id, CodingSnapshot.day >= since)
        .order_by(CodingSnapshot.day)
    )  # fmt: skip
    out.trend = [TrendPoint(day=s.day, rating=s.rating, solved_total=s.solved_total)
                 for s in snaps]  # fmt: skip
    return out


@router.get("/coding")
async def practice(user: VerifiedUser, session: SessionDep) -> PracticeOut:
    profiles = await _profiles(session, user.id)
    settings = await get_user_settings(session, user.id)
    summary = insights.summary(profiles, settings.weekly_solve_goal, datetime.now(UTC).date())
    return PracticeOut(profiles=[await _out(session, p) for p in profiles], **summary)


@router.put("/coding/goal")
async def set_goal(body: GoalIn, user: VerifiedUser, session: SessionDep) -> GoalIn:
    settings = await get_user_settings(session, user.id)
    settings.weekly_solve_goal = body.weekly_solve_goal
    await session.commit()
    return body


_contests: tuple[float, list[dict[str, Any]]] = (0.0, [])


@router.get("/coding/contests")
async def contests(user: VerifiedUser) -> list[dict[str, Any]]:
    """Upcoming Codeforces rounds (cached for six hours); AtCoder and LeetCode are linked."""
    global _contests
    if time.monotonic() - _contests[0] > 6 * 3600 or not _contests[1]:
        try:
            async with HttpFetcher(max_retries=1, timeout=15) as fetcher:
                upcoming = await codeforces.upcoming_contests(fetcher, datetime.now(UTC))
            _contests = (time.monotonic(), upcoming)
        except SourceError:
            return _contests[1]
    return _contests[1]


@router.put("/coding/{platform}", dependencies=[Depends(limit("coding_link", per_user=(20, 3600)))])
async def link(
    platform: Platform, body: HandleIn, user: VerifiedUser, session: SessionDep
) -> CodingProfileOut:
    """Link (or change) a handle. A new handle needs proving again."""
    row = await session.scalar(
        select(CodingProfile).where(CodingProfile.user_id == user.id,
                                    CodingProfile.platform == platform)
    )  # fmt: skip
    handle = body.handle.strip()
    if row is None:
        row = CodingProfile(user_id=user.id, platform=platform, handle=handle,
                            source="api" if server_syncs(platform) else "extension")  # fmt: skip
        session.add(row)
    elif row.handle.lower() != handle.lower():
        row.handle, row.verified_at, row.verify_code = handle, None, ""
        row.synced_at, row.solved_ids, row.cursor, row.activity = None, [], 0, {}
    await session.commit()
    if server_syncs(platform):
        await enqueue("sync_coding_profile", str(row.id))
    return await _out(session, row)


@router.delete("/coding/{platform}", status_code=204)
async def unlink(platform: Platform, user: VerifiedUser, session: SessionDep) -> None:
    await session.delete(await _owned(session, user.id, platform))
    await session.commit()


@router.patch("/coding/{platform}")
async def update(
    platform: Platform, body: ProfileUpdate, user: VerifiedUser, session: SessionDep
) -> CodingProfileOut:
    row = await _owned(session, user.id, platform)
    row.target_rating = body.target_rating
    await session.commit()
    return await _out(session, row)


@router.post("/coding/{platform}/sync")
async def sync_now(platform: Platform, user: VerifiedUser, session: SessionDep) -> CodingProfileOut:
    row = await _owned(session, user.id, platform)
    if not server_syncs(platform):
        raise HTTPException(400, "Open your LeetCode profile and press “Save my LeetCode stats” "
                                 "in the FindIntern extension.")  # fmt: skip
    if row.synced_at and datetime.now(UTC) - row.synced_at < MANUAL_EVERY:
        raise HTTPException(429, "Synced a few minutes ago. Try again in ten minutes.")
    row.synced_at = datetime.now(UTC)  # holds off repeat presses while the worker runs
    await session.commit()
    await enqueue("sync_coding_profile", str(row.id))
    return await _out(session, row)


class VerifyStart(BaseModel):
    steps: list[str]
    code: str = ""
    expires_at: datetime


@router.post("/coding/{platform}/verify/start")
async def verify_start(platform: Platform, user: VerifiedUser, session: SessionDep) -> VerifyStart:
    row = await _owned(session, user.id, platform)
    now = datetime.now(UTC)
    if platform == "leetcode":
        raise HTTPException(400, "LeetCode is verified by the extension: open your profile on "
                                 "leetcode.com while signed in and save your stats.")  # fmt: skip
    row.verify_started_at = now
    if platform == "codeforces":
        row.verify_code = ""
        steps = [
            "Open codeforces.com/problemset/problem/4/A (Watermelon) while signed in as "
            f"{row.handle}.",
            "Submit any code that doesn't compile, e.g. just the word: findintern",
            "Come back here within 15 minutes and press Check.",
        ]
    else:
        row.verify_code = f"findintern-{secrets.token_hex(3)}"
        steps = [
            f"Open atcoder.jp → Settings → General while signed in as {row.handle}.",
            f"Set Affiliation to {row.verify_code} and save. You can change it back afterwards.",
            "Come back here within 15 minutes and press Check.",
        ]
    await session.commit()
    return VerifyStart(steps=steps, code=row.verify_code, expires_at=now + VERIFY_WINDOW)


@router.post("/coding/{platform}/verify/check",
             dependencies=[Depends(limit("coding_verify", per_user=(20, 3600)))])  # fmt: skip
async def verify_check(
    platform: Platform, user: VerifiedUser, session: SessionDep
) -> CodingProfileOut:
    row = await _owned(session, user.id, platform)
    started = row.verify_started_at
    if platform == "leetcode" or started is None:
        raise HTTPException(400, "Start verification first.")
    if datetime.now(UTC) - started > VERIFY_WINDOW:
        raise HTTPException(400, "That took longer than 15 minutes. Start again.")
    try:
        async with HttpFetcher(max_retries=1, min_interval=codeforces.MIN_INTERVAL) as fetcher:
            if platform == "codeforces":
                ok = await codeforces.proved(fetcher, row.handle, started)
            else:
                page = await atcoder.read_profile(fetcher, row.handle)
                ok = bool(row.verify_code) and row.verify_code in page.affiliation
    except SourceError as exc:
        raise HTTPException(502, f"Couldn't check just now: {exc}") from exc
    if not ok:
        raise HTTPException(400, "Not found yet. Check the steps, wait a minute, and try again.")
    row.verified_at, row.verify_code, row.verify_started_at = datetime.now(UTC), "", None
    await session.commit()
    return await _out(session, row)


@router.post("/coding/{platform}/fact")
async def add_to_resume(platform: Platform, user: VerifiedUser, session: SessionDep) -> FactOut:
    """Write the verified stats as one achievement on the profile. Facts need re-confirming."""
    row = await _owned(session, user.id, platform)
    if row.verified_at is None:
        raise HTTPException(400, "Prove the handle is yours first, so the numbers can be trusted.")
    if not row.synced_at or row.sync_error:
        raise HTTPException(400, "Sync your stats first.")
    profile = await session.get(Profile, user.id)
    if profile is None:
        raise HTTPException(400, "Fill in your profile first.")
    text = insights.resume_line(row)
    facts = ProfileFacts.model_validate(profile.facts or {})
    bullet_id = f"cp-{platform}"
    facts.achievements = [b for b in facts.achievements if b.id != bullet_id]
    facts.achievements.append(Bullet(id=bullet_id, text=text))
    profile.facts = ensure_ids(facts).model_dump()
    links = Links.model_validate(profile.links or {})
    url = profile_url(platform, row.handle)
    if url not in links.other and len(links.other) < 10:
        links.other.append(url)
    profile.links = links.model_dump()
    profile.facts_confirmed_at = None  # any edit needs a fresh look before it's used
    await session.commit()
    return FactOut(text=text, message="Added to your achievements. Review and confirm your facts "
                                      "on Profile so drafts and resumes can use it.")  # fmt: skip


class LeetCodeSaved(BaseModel):
    handle: str
    solved_total: int


@router.post("/extension/coding/leetcode")
async def save_leetcode(
    body: leetcode.ExtensionPayload, user: TokenUser, session: SessionDep
) -> LeetCodeSaved:
    """From the extension, on leetcode.com: the signed-in student's own stats."""
    now = datetime.now(UTC)
    try:
        stats = leetcode.parse(body.data, now)
    except SourceError as exc:
        raise HTTPException(422, str(exc)) from exc
    if stats.handle.lower() != body.signed_in_as.lower():
        raise HTTPException(422, "Those stats belong to a different LeetCode account.")
    row = await session.scalar(
        select(CodingProfile).where(CodingProfile.user_id == user.id,
                                    CodingProfile.platform == "leetcode")
    )  # fmt: skip
    if row is None:
        row = CodingProfile(user_id=user.id, platform="leetcode", handle=stats.handle)
        session.add(row)
        await session.flush()
    elif row.handle.lower() != stats.handle.lower():
        row.max_rating = None
    row.source, row.verified_at = "extension", now  # signed in on leetcode.com: it's theirs
    await apply(session, row, stats, now)
    await session.commit()
    return LeetCodeSaved(handle=row.handle, solved_total=row.solved_total)
