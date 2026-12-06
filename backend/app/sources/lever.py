"""Lever public postings API: https://github.com/lever/postings-api"""

from collections.abc import AsyncIterator
from typing import Any

from app.sources.base import BOARD_RUN_EVERY, Board, HarvestContext, RawJob, Source
from app.sources.boards import iter_boards
from app.sources.normalize import parse_datetime, text_from_html

_WORKPLACE = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite", "on-site": "onsite"}


class Lever(Source):
    name = "lever"
    display_name = "Lever company boards"
    homepage = "https://www.lever.co"
    apply_capability = "prepare"
    complete_listing = True
    uses_boards = True
    run_every = BOARD_RUN_EVERY
    terms_note = "Official public postings API, intended for showing jobs on other sites."

    @staticmethod
    def board_url(token: str) -> str:
        return f"https://api.lever.co/v0/postings/{token}?mode=json"

    @staticmethod
    def parse(board: Board, data: list[dict[str, Any]]) -> list[RawJob]:
        jobs = []
        for j in data:
            cats = j.get("categories") or {}
            sections = [j.get("descriptionPlain", "")]
            for lst in j.get("lists") or []:
                if isinstance(lst, dict):
                    sections.append(lst.get("text", ""))
                    sections.append(text_from_html(lst.get("content", "")))
            sections.append(j.get("additionalPlain", ""))
            locations = cats.get("allLocations") or [cats.get("location", "")]
            jobs.append(
                RawJob(
                    external_id=j["id"],
                    board=board.token,
                    url=j["hostedUrl"],
                    apply_url=j.get("applyUrl") or j["hostedUrl"],
                    company=board.company,
                    role=j["text"],
                    location=", ".join(loc for loc in locations if loc),
                    workplace=_WORKPLACE.get((j.get("workplaceType") or "").lower(), ""),
                    job_type_hint=cats.get("commitment", ""),
                    description="\n".join(s for s in sections if s)[:20_000],
                    posted_at=parse_datetime(j.get("createdAt")),
                    raw={"team": cats.get("team", ""), "country": j.get("country", "")},
                )
            )
        return jobs

    async def discover(self, ctx: HarvestContext) -> AsyncIterator[RawJob]:
        async for board, data in iter_boards(ctx, self.board_url):
            for job in self.parse(board, data):
                yield job
