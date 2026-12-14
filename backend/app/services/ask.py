"""Ask FindIntern in plain words: "react internships near me above 15k this week".

The rules in `services/understand.py` read almost every question. AI is asked only when
several words are left that the rules couldn't place, only for a signed-in student, and it only
names filters: every job shown still comes from the database. A question never ends on an
empty page: the strictest filters are dropped one at a time, and the page says which.
"""

import asyncio
import hashlib
import logging
import uuid
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Preferences, Profile, UserSettings
from app.schemas.jobs import Understood
from app.schemas.preferences import PreferencesData
from app.schemas.profile import ProfileFacts
from app.services.llm import LLMError, for_user, get_llm, llm_available
from app.services.places import CITIES, CITY_NAMES, place_names
from app.services.understand import SKILLS, Query, understand

log = logging.getLogger(__name__)

AI_TIMEOUT = 8.0
AI_CACHE_SECONDS = 86_400
# Words the rules couldn't place, before AI is asked what the question means.
AI_AFTER_UNKNOWN_WORDS = 3
_cache: dict[str, str] = {}  # tests
_redis: Redis | None = None

KIND_WORDS = {
    "internship": "internships", "fresher": "fresher jobs",
    "early": "internships and fresher jobs", "experienced": "jobs for experienced people",
    "full_time": "full-time jobs", "part_time": "part-time jobs", "contract": "contract jobs",
}  # fmt: skip
# What is dropped first when nothing fits: pay, then how new, then experience, then the city.
RELAX_ORDER = ("min_stipend", "max_age_days", "max_years", "location")


@dataclass
class Base:
    """The filters already set on the page; the question's words change them."""

    job_type: str = ""
    workplace: str = ""
    location: str = ""
    min_stipend: int | None = None
    max_years: int | None = None
    max_age_days: int | None = None
    paid_only: bool = False


class _AIRead(BaseModel):
    keywords: list[str] = Field(default_factory=list, max_length=4)
    kind: Literal["", "internship", "fresher", "experienced", "full_time", "part_time",
                  "contract"] = ""  # fmt: skip
    remote: bool = False
    city: str = Field(default="", max_length=60)
    min_pay_per_month: int | None = Field(default=None, ge=0, le=10_000_000)
    max_years: int | None = Field(default=None, ge=0, le=50)
    posted_within_days: int | None = Field(default=None, ge=1, le=365)


_AI_SYSTEM = (
    "Turn a job seeker's request into search filters for an Indian jobs site. Use only what the "
    "request says and leave everything else empty. keywords: up to 4 skill or job-title words to "
    "search for, in English. kind: the kind of job if named. city: one city in India if named. "
    "min_pay_per_month: rupees a month (divide a yearly figure by 12). max_years: the most years "
    "of experience the person has or wants. posted_within_days: only if they ask for new jobs."
)


def rupees(amount: int) -> str:
    """₹ with Indian digit groups: ₹1,50,000."""
    digits = str(amount)
    if len(digits) <= 3:
        return f"₹{digits}"
    head, tail = digits[:-3], digits[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "₹" + ",".join([head, *groups, tail]) if head else "₹" + ",".join([*groups, tail])


def place_label(location: str) -> str:
    return CITY_NAMES.get(location, location.title())


def describe(u: Understood) -> str:
    """The question as a plain sentence, e.g. "Showing remote “react” internships in Pune
    paying ₹20,000+ a month, posted in the last 7 days"."""
    what = KIND_WORDS.get(u.job_type, "jobs")
    if u.q:
        what = f"“{u.q}” {what}"
    if u.workplace:
        what = f"{u.workplace.replace('onsite', 'on-site')} {what}"
    parts = [f"Showing {what}"]
    if u.location:
        parts.append(f"in {place_label(u.location)}")
    if u.min_stipend:
        yearly = u.job_type not in ("internship", "early") and u.min_stipend >= 40_000
        parts.append(
            f"paying ₹{round(u.min_stipend * 12 / 100_000, 1):g} lakh a year or more" if yearly
            else f"paying {rupees(u.min_stipend)}+ a month"
        )  # fmt: skip
    elif u.paid_only:
        parts.append("that pay")
    if u.max_years is not None:
        parts.append(f"asking up to {u.max_years} year{'s' if u.max_years != 1 else ''}")
    sentence = " ".join(parts)
    if u.max_age_days:
        when = ("posted today" if u.max_age_days == 1
                else f"posted in the last {u.max_age_days} days")  # fmt: skip
        sentence += f", {when}"
    return sentence + "."


def _merge(q: Query, base: Base) -> Understood:
    """The question's words over the filters already on the page."""
    return Understood(
        q=" ".join(q.terms),
        job_type=q.kind or base.job_type,
        workplace=q.workplace or base.workplace,
        location=q.location or base.location,
        min_stipend=q.min_pay or base.min_stipend,
        max_years=q.max_years if q.max_years is not None else base.max_years,
        max_age_days=q.max_age_days or base.max_age_days,
        paid_only=q.paid_only or base.paid_only,
        fixed=[f"{typed} → {read.title()}" for typed, read in q.fixed],
    )


def _city_key(text: str) -> str:
    names = place_names(text)
    for key, aliases in CITIES.items():
        if names and names[0] in aliases:
            return key
    return text.strip().lower()


async def home_city(session: AsyncSession, user_id: uuid.UUID) -> str:
    """Where "near me" is: the first city in their preferences, else their profile's."""
    prefs_row = await session.get(Preferences, user_id)
    prefs = PreferencesData.model_validate(prefs_row.data if prefs_row else {})
    for place in prefs.locations:
        if place.strip() and place.strip().lower() not in ("remote", "anywhere", "india"):
            return _city_key(place.split(",")[0])
    profile = await session.get(Profile, user_id)
    if profile and profile.location.strip():
        return _city_key(profile.location.split(",")[0])
    return ""


def _unknown_words(terms: list[str]) -> int:
    return sum(1 for t in terms if t not in SKILLS and not any(c.isdigit() for c in t))


def _cache_key(text: str) -> str:
    return "fi:ask:" + hashlib.sha256(" ".join(text.lower().split()).encode()).hexdigest()[:32]


async def _cached(key: str) -> str | None:
    if get_settings().env == "test":
        return _cache.get(key)
    global _redis
    try:
        _redis = _redis or Redis.from_url(get_settings().redis_url)
        raw = await _redis.get(key)
        return raw.decode() if raw else None
    except (RedisError, OSError):
        return None


async def _remember(key: str, value: str) -> None:
    if get_settings().env == "test":
        _cache[key] = value
        return
    global _redis
    try:
        _redis = _redis or Redis.from_url(get_settings().redis_url)
        await _redis.set(key, value, ex=AI_CACHE_SECONDS)
    except (RedisError, OSError):
        pass


async def _ai_read(session: AsyncSession, user_id: uuid.UUID, text: str) -> _AIRead | None:
    key = _cache_key(text)
    if (hit := await _cached(key)) is not None:
        return _AIRead.model_validate_json(hit)
    settings = await session.get(UserSettings, user_id)
    if not llm_available(settings):
        return None
    llm = for_user(get_llm(settings), user_id)
    if llm is None:
        return None
    try:
        read = await asyncio.wait_for(
            llm.generate_json(system=_AI_SYSTEM, prompt=f"Request: {text[:300]}", schema=_AIRead),
            AI_TIMEOUT,
        )
    except (LLMError, TimeoutError) as exc:
        log.info("ask: AI couldn't read the question, using the rules: %s", exc)
        return None
    await _remember(key, read.model_dump_json())
    return read


def _with_ai(u: Understood, read: _AIRead) -> Understood:
    """AI fills only what the rules left empty, and replaces the words to search for."""
    words = [w.lower() for w in read.keywords if w.strip()]
    return u.model_copy(update={
        "q": " ".join(words)[:200] if words else u.q,
        "job_type": u.job_type or read.kind,
        "workplace": u.workplace or ("remote" if read.remote else ""),
        "location": u.location or (_city_key(read.city) if read.city else ""),
        "min_stipend": u.min_stipend or read.min_pay_per_month,
        "max_years": u.max_years if u.max_years is not None else read.max_years,
        "max_age_days": u.max_age_days or read.posted_within_days,
        "used_ai": True,
    })  # fmt: skip


async def _count(session: AsyncSession, u: Understood) -> int:
    from app.api.jobs import filtered_jobs

    stmt = filtered_jobs(
        u.q, job_type=u.job_type, workplace=u.workplace, paid_only=u.paid_only,
        min_stipend=u.min_stipend, max_age_days=u.max_age_days, location=u.location,
        max_years=u.max_years,
    )  # fmt: skip
    return await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0


_DROP_LABEL = {
    "min_stipend": "the pay", "max_age_days": "how new", "max_years": "the experience",
    "location": "the city",
}  # fmt: skip


async def ask(
    session: AsyncSession, text: str, base: Base | None = None,
    user_id: uuid.UUID | None = None, *, allow_ai: bool = False,
) -> Understood:  # fmt: skip
    """Read the question, apply it over the page's filters, and make sure something shows."""
    base = base or Base()
    query = understand(text, base.job_type, base.workplace)
    u = _merge(query, base)
    notes = []
    if query.near_me and not query.location:
        city = await home_city(session, user_id) if user_id else ""
        if city:
            u.location = city
        else:
            notes.append("Add your city in Preferences so “near me” knows where you are.")
    wants_ai = allow_ai and user_id and _unknown_words(query.terms) >= AI_AFTER_UNKNOWN_WORDS
    if wants_ai and user_id and (read := await _ai_read(session, user_id, text)):
        u = _with_ai(u, read)

    u.total = await _count(session, u)
    if u.total == 0:
        original, tried = u, u
        for name in RELAX_ORDER:
            if getattr(tried, name) in (None, "", 0):
                continue
            tried = tried.model_copy(update={name: None if name != "location" else "",
                                             "relaxed": [*tried.relaxed, name]})  # fmt: skip
            if name == "min_stipend":
                tried.paid_only = False
            tried.total = await _count(session, tried)
            if tried.total:
                break
        if tried.total:
            dropped = " and ".join(_DROP_LABEL[n] for n in tried.relaxed)
            notes.insert(0, f"Nothing matched {describe(original)[8:-1]}, so FindIntern "
                            f"left out {dropped}.")  # fmt: skip
            u = tried
        else:
            notes.insert(0, "Nothing matches that yet. Try fewer words, or another city.")
    u.summary = describe(u)
    u.note = " ".join(notes)
    return u


async def examples(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    """Ready questions built from the student's own profile, to tap instead of type."""
    prefs_row = await session.get(Preferences, user_id)
    prefs = PreferencesData.model_validate(prefs_row.data if prefs_row else {})
    profile = await session.get(Profile, user_id)
    facts = ProfileFacts.model_validate(profile.facts if profile else {})
    city = await home_city(session, user_id)
    internships = "internship" in prefs.job_types
    experienced = (prefs.experience_years or 0) >= 2
    kind = "internships" if internships else "jobs"
    skill = (facts.skills or prefs.keywords or [""])[0]
    role = prefs.roles[0] if prefs.roles else ""
    out = []
    if city:
        out.append(f"{(role or skill).strip()} {kind} in {place_label(city)}".strip())
    out.append(f"Remote {kind} above {'₹10k' if internships else '5 lpa'}")
    if skill:
        out.append(f"New {skill} {kind} this week")
    if experienced:
        out.append(f"{role or skill} jobs up to {(prefs.experience_years or 0) + 1} years")
    else:
        out.append("Jobs with no experience needed" if not internships
                   else "Paid internships posted today")  # fmt: skip
    unique: dict[str, str] = {}
    for e in out:
        if e:
            unique.setdefault(e.lower(), e[0].upper() + e[1:])
    return list(unique.values())[:5]
