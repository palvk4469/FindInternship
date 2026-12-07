"""SmartRecruiters public Posting API: https://developers.smartrecruiters.com/docs/posting-api

The API is meant for showing a company's open jobs on other sites and needs no key. Large
companies list thousands of postings, so FindIntern keeps only internships and entry-level
roles, and reads the full description (one request each) only for postings it hasn't seen.
"""

import re
from collections.abc import AsyncIterator
from typing import Any

from app.sources.base import BOARD_RUN_EVERY, Board, HarvestContext, RawJob, Source
from app.sources.fetch import BlockedError, SourceError
from app.sources.normalize import parse_datetime, text_from_html

API = "https://api.smartrecruiters.com/v1/companies"
PAGE = 100
MAX_PAGES = 20  # 2,000 postings per company
DETAILS_PER_RUN = 60
STUDENT_TITLE = re.compile(
    r"\b(intern|internship|trainee|apprentice|graduate|new grad|fresher|student|co-?op)\b", re.I
)
STUDENT_LEVELS = {"internship", "entry_level"}
SECTIONS = ("jobDescription", "qualifications", "additionalInformation")


def is_student_role(posting: dict[str, Any]) -> bool:
    level = (posting.get("experienceLevel") or {}).get("id", "")
    kind = (posting.get("typeOfEmployment") or {}).get("label", "")
    return (
        level in STUDENT_LEVELS
        or bool(STUDENT_TITLE.search(posting.get("name", "")))
        or bool(STUDENT_TITLE.search(kind))
    )


def _location(loc: dict[str, Any]) -> tuple[str, str]:
    place = loc.get("fullLocation") or ", ".join(
        p for p in (loc.get("city"), loc.get("region"), loc.get("country")) if p
    )
    # Their fullLocation leaves a gap for a missing region: "Bursa, , Türkiye".
    place = ", ".join(part.strip() for part in place.split(",") if part.strip())
    workplace = "remote" if loc.get("remote") else "hybrid" if loc.get("hybrid") else ""
    return place, workplace


def parse_posting(board: Board, posting: dict[str, Any], detail: dict[str, Any] | None) -> RawJob:
    place, workplace = _location(posting.get("location") or {})
    url = (detail or {}).get(
        "postingUrl"
    ) or f"https://jobs.smartrecruiters.com/{board.token}/{posting['id']}"
    description = ""
    if detail:
        sections = (detail.get("jobAd") or {}).get("sections") or {}
        description = "\n\n".join(
            text_from_html((sections.get(name) or {}).get("text", "")) for name in SECTIONS
        ).strip()
    return RawJob(
        external_id=str(posting["id"]),
        board=board.token,
        url=url,
        apply_url=(detail or {}).get("applyUrl") or url,
        company=(posting.get("company") or {}).get("name") or board.company,
        role=posting.get("name", ""),
        location=place,
        workplace=workplace,
        job_type_hint=(posting.get("typeOfEmployment") or {}).get("label", ""),
        description=description[:20_000],
        posted_at=parse_datetime(posting.get("releasedDate")),
        raw={"level": (posting.get("experienceLevel") or {}).get("id", "")},
    )


class SmartRecruiters(Source):
    name = "smartrecruiters"
    display_name = "SmartRecruiters company boards"
    homepage = "https://www.smartrecruiters.com"
    apply_capability = "prepare"
    complete_listing = True
    uses_boards = True
    run_every = BOARD_RUN_EVERY
    terms_note = (
        "Official public Posting API, intended for showing jobs on other sites. Only internships "
        "and entry-level roles are kept."
    )

    @staticmethod
    def board_url(token: str) -> str:
        return f"{API}/{token}/postings?limit={PAGE}"

    async def _listing(
        self, ctx: HarvestContext, board: Board
    ) -> tuple[list[dict[str, Any]], bool]:
        """Every posting on the board, and whether the whole board was read."""
        postings: list[dict[str, Any]] = []
        for page in range(MAX_PAGES):
            data = await ctx.fetcher.get_json(f"{self.board_url(board.token)}&offset={page * PAGE}")
            content = data.get("content", []) if isinstance(data, dict) else []
            postings += [p for p in content if isinstance(p, dict) and p.get("id")]
            if not content or len(postings) >= int(data.get("totalFound", 0)):
                return postings, True
        return postings, False

    async def discover(self, ctx: HarvestContext) -> AsyncIterator[RawJob]:
        details = 0
        for board in ctx.boards:
            try:
                postings, complete = await self._listing(ctx, board)
            except BlockedError:
                raise
            except SourceError as exc:
                ctx.board_errors[board.token] = str(exc)[:500]
                continue
            kept = [p for p in postings if is_student_role(p)]
            ctx.board_counts[board.token] = len(kept)
            if complete:
                ctx.completed_boards.add(board.token)
            for posting in kept:
                external_id = str(posting["id"])
                if external_id in ctx.known_ids:
                    yield RawJob(external_id=external_id, url="https://jobs.smartrecruiters.com/",
                                 company=board.company, role="", touch_only=True)  # fmt: skip
                    continue
                if details >= DETAILS_PER_RUN:
                    continue  # picked up on the next run
                try:
                    detail = await ctx.fetcher.get_json(
                        f"{API}/{board.token}/postings/{external_id}"
                    )
                except BlockedError:
                    raise
                except SourceError:
                    detail = None
                details += 1
                yield parse_posting(board, posting, detail)
