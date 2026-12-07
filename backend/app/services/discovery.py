"""Finding company job boards worth tracking.

Big companies post on their own ATS boards (Greenhouse, Lever, Ashby, SmartRecruiters, Recruitee,
Workable, Breezy HR)
long before, or instead of, job portals. Workday career sites are recognised but never read: see
docs/ethics.md. Three ways boards are found here:

1. A student suggests a company: its careers link is recognised (`detect`), or likely board names
   are tried (`guess_tokens`), and the board is checked (`probe`).
2. Links already in stored listings: a job from a portal often points at the company's ATS board
   (`mine_boards`).
3. An admin runs `python -m app.cli discover-boards <file> --save`.

Every find lands in the admin's suggestion queue with its job counts; nothing is tracked until an
admin presses Track.
"""

import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BoardSuggestion, CompanyBoard, Job
from app.sources import BOARD_PROVIDERS, SOURCES
from app.sources.boards import board_company, board_jobs
from app.sources.fetch import BlockedError, HttpFetcher, SourceError
from app.sources.normalize import normalize_company

log = logging.getLogger(__name__)

PROVIDERS = ("greenhouse", "lever", "ashby", "smartrecruiters", "recruitee", "workable", "breezy")
UNSUPPORTED = {
    "workday": "Workday career sites aren't supported: their API isn't offered for reuse and "
    "they refuse automated requests (see docs/ethics.md).",
}
GUESSABLE = ("greenhouse", "lever", "ashby", "workable")  # named after the company, cheap to try
MAX_GUESSES = 12
MINE_PROBES = 200

INDIA = re.compile(
    r"india|bengaluru|bangalore|mumbai|delhi|gurgaon|gurugram|noida|pune|hyderabad|chennai|"
    r"kolkata|ahmedabad|jaipur|kochi|indore|chandigarh|remote - in\b",
    re.I,
)
STUDENT = re.compile(
    r"\b(intern|internship|trainee|apprentice|graduate|new grad|fresher|student)\b", re.I
)

_BOARD = r"([A-Za-z0-9_.-]+)"
_DETECT: list[tuple[re.Pattern[str], str]] = [
    (re.compile(rf"^https?://boards-api\.greenhouse\.io/v1/boards/{_BOARD}", re.I), "greenhouse"),
    (
        re.compile(
            rf"^https?://(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/embed/job_board\?for="
            rf"{_BOARD}",
            re.I,
        ),
        "greenhouse",
    ),  # fmt: skip
    (
        re.compile(rf"^https?://(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/{_BOARD}", re.I),
        "greenhouse",
    ),  # fmt: skip
    (re.compile(rf"^https?://jobs\.(?:eu\.)?lever\.co/{_BOARD}", re.I), "lever"),
    (re.compile(rf"^https?://api\.lever\.co/v0/postings/{_BOARD}", re.I), "lever"),
    (re.compile(rf"^https?://jobs\.ashbyhq\.com/{_BOARD}", re.I), "ashby"),
    (
        re.compile(rf"^https?://(?:jobs|careers)\.smartrecruiters\.com/{_BOARD}", re.I),
        "smartrecruiters",
    ),  # fmt: skip
    (re.compile(r"^https?://([a-z0-9-]+)\.recruitee\.com", re.I), "recruitee"),
    (
        re.compile(
            rf"^https?://apply\.workable\.com/(?:api/v\d/(?:widget/)?accounts/)?{_BOARD}", re.I
        ),
        "workable",
    ),
    (re.compile(r"^https?://([a-z0-9-]+)\.breezy\.hr", re.I), "breezy"),
]
_WORKDAY = re.compile(
    r"^https?://([a-z0-9-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?([A-Za-z0-9_-]+)",
    re.I,
)
_NOT_TOKENS = {
    "embed",
    "v1",
    "jobs",
    "job",
    "j",
    "api",
    "wday",
    "careers",
    "search",
    "en-us",
    "app",
    "www",
}
ATS_LIKE = (
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "smartrecruiters.com",
    "recruitee.com",
    "apply.workable.com",
    "breezy.hr",
)
_URL = re.compile(r"https?://[^\s<>()\"'\]]+", re.I)
_LEGAL = {"pvt", "private", "ltd", "limited", "inc", "llc", "llp", "corp", "corporation", "co",
          "gmbh", "plc", "sa", "ag", "bv"}  # fmt: skip


@dataclass
class Found:
    provider: str
    token: str
    company: str
    job_count: int
    india_count: int
    student_count: int


def detect(url: str) -> tuple[str, str] | None:
    """(provider, board token) for a careers link on a known ATS, else None. May name a provider
    in UNSUPPORTED, so callers can say why instead of "not recognised"."""
    url = url.strip()
    m = _WORKDAY.match(url)
    if m and m.group(3).lower() not in _NOT_TOKENS:
        return "workday", f"{m.group(1).lower()}.{m.group(2).lower()}/{m.group(3)}"
    for pattern, provider in _DETECT:
        m = pattern.match(url)
        if m and m.group(1).lower() not in _NOT_TOKENS:
            return provider, m.group(1).rstrip(".")
    return None


def guess_tokens(company: str) -> list[str]:
    """Board names companies usually pick: "Acme Labs" -> acmelabs, acme-labs, acme."""
    words = re.findall(r"[a-z0-9]+", company.lower())
    while len(words) > 1 and words[-1] in _LEGAL:
        words.pop()
    if not words:
        return []
    out = ["".join(words), "-".join(words), words[0]]
    return [t for t in dict.fromkeys(out) if len(t) >= 2]


def _rows(provider: str, jobs: list[Any]) -> list[tuple[str, str]]:
    """(title, location text) per job, whatever the provider calls them."""
    rows = []
    for j in jobs:
        if not isinstance(j, dict):
            continue
        title = str(j.get("title") or j.get("text") or j.get("name") or "")
        place = (
            j.get("location") or j.get("categories") or j.get("locationsText")
            or j.get("locations") or j.get("country") or ""
        )  # fmt: skip
        rows.append((title, str(place)))
    return rows


async def probe(fetcher: HttpFetcher, provider: str, token: str) -> Found:
    """Check a board exists and count what it lists. Raises SourceError if it doesn't."""
    if provider not in PROVIDERS:
        raise SourceError(UNSUPPORTED.get(provider, f"Unknown provider {provider}"))
    source = SOURCES[provider]
    data = await fetcher.get_json(source.board_url(token))  # type: ignore[attr-defined]
    jobs = board_jobs(data)
    company = board_company(jobs) or (str(data.get("name") or "") if isinstance(data, dict) else "")
    if provider == "smartrecruiters" and not jobs:
        # Unknown companies get an empty list rather than a 404.
        raise SourceError(f"SmartRecruiters has no open jobs for {token}")
    rows = _rows(provider, jobs)
    return Found(
        provider=provider, token=token, company=company, job_count=len(rows),
        india_count=sum(bool(INDIA.search(r[1])) for r in rows),
        student_count=sum(bool(STUDENT.search(r[0])) for r in rows),
    )  # fmt: skip


async def track(
    session: AsyncSession, provider: str, token: str, company: str, job_count: int = 0
) -> CompanyBoard:
    """Start tracking a board. The caller commits, then enqueues "harvest_source"."""
    existing = await session.scalar(
        select(CompanyBoard).where(CompanyBoard.provider == provider, CompanyBoard.token == token)
    )
    if existing is not None:
        existing.enabled = True
        return existing
    board = CompanyBoard(provider=provider, token=token, company=company[:200] or token,
                         job_count=job_count)  # fmt: skip
    session.add(board)
    await session.flush()
    return board


def _apply(row: BoardSuggestion, found: Found | None, error: str, now: datetime) -> None:
    row.checked_at, row.check_error = now, error[:300]
    if found is not None:
        row.provider, row.token = found.provider, found.token
        row.job_count, row.india_count = found.job_count, found.india_count
        row.student_count = found.student_count


async def check_suggestion(
    session: AsyncSession, suggestion_id: Any, fetcher: HttpFetcher | None = None
) -> None:
    """Find the public board for a suggested company and record what it lists."""
    row = await session.get(BoardSuggestion, suggestion_id)
    if row is None:
        return
    found_at = detect(row.url) if row.url else None
    if found_at and found_at[0] in UNSUPPORTED:
        _apply(row, None, UNSUPPORTED[found_at[0]], datetime.now(UTC))
        await session.commit()
        return
    candidates = [found_at] if found_at else [
        (p, t) for t in guess_tokens(row.company) for p in GUESSABLE
    ][:MAX_GUESSES]  # fmt: skip
    best: Found | None = None
    own = fetcher is None
    fetcher = fetcher or HttpFetcher(max_retries=0)
    try:
        for provider, token in candidates:
            try:
                found = await probe(fetcher, provider, token)
            except BlockedError:
                break
            except SourceError:
                continue
            if found.job_count and (best is None or found.job_count > best.job_count):
                best = found
            if found_at:
                best = found
                break
    finally:
        if own:
            await fetcher.__aexit__()
    error = "" if best else (
        "That careers link isn't a board we can read yet." if row.url and not found_at
        else "No public job board found under the usual names. Add it by hand if you know it."
    )  # fmt: skip
    _apply(row, best, error, datetime.now(UTC))
    await session.commit()


async def save_found(session: AsyncSession, found: list[Found], *, commit: bool = True) -> int:
    """Queue finds for the admin, skipping boards already tracked or queued. Returns how many."""
    known = await _known(session)
    now, added = datetime.now(UTC), 0
    for f in found:
        if (f.provider, f.token.lower()) in known:
            continue
        name = f.company or f.token
        row = BoardSuggestion(user_id=None, origin="discovered", company=name[:200],
                              company_norm=normalize_company(name) or f.token.lower())  # fmt: skip
        _apply(row, f, "", now)
        session.add(row)
        known.add((f.provider, f.token.lower()))
        added += 1
    if commit:
        await session.commit()
    return added


async def _known(session: AsyncSession) -> set[tuple[str, str]]:
    boards = await session.execute(select(CompanyBoard.provider, CompanyBoard.token))
    suggested = await session.execute(
        select(BoardSuggestion.provider, BoardSuggestion.token).where(
            BoardSuggestion.provider != ""
        )
    )
    return {(p, t.lower()) for p, t in [*boards.all(), *suggested.all()]}


async def mine_boards(
    session: AsyncSession, fetcher: HttpFetcher | None = None, limit: int = MINE_PROBES
) -> int:
    """Queue boards that stored listings link to but nobody tracks yet. Returns how many."""
    known = await _known(session)
    like = [
        col.ilike(f"%{host}%")
        for host in ATS_LIKE
        for col in (Job.apply_url, Job.url, Job.description)
    ]
    rows = await session.execute(
        select(Job.company, Job.apply_url, Job.url, Job.description)
        .where(Job.status == "open", Job.source.notin_(BOARD_PROVIDERS), or_(*like))
        .limit(5000)
    )
    pending: dict[tuple[str, str], str] = {}
    for company, apply_url, url, description in rows.all():
        links = [apply_url, url, *_URL.findall((description or "")[:20_000])]
        for link in links:
            hit = detect(link or "")
            if hit and hit[0] in PROVIDERS and (hit[0], hit[1].lower()) not in known:
                pending.setdefault(hit, company)
    added = 0
    own = fetcher is None
    fetcher = fetcher or HttpFetcher(max_retries=0)
    try:
        for (provider, token), company in list(pending.items())[:limit]:
            try:
                found = await probe(fetcher, provider, token)
            except SourceError:  # including BlockedError: try the next one
                continue
            if not found.job_count:
                continue
            found.company = found.company or company
            added += await save_found(session, [found], commit=False)
            known.add((provider, token.lower()))
        await session.commit()
    finally:
        if own:
            await fetcher.__aexit__()
    return added
