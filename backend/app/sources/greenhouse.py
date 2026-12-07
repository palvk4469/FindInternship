"""Greenhouse public Job Board API: https://developers.greenhouse.io/job-board.html"""

from collections.abc import AsyncIterator
from typing import Any

from app.sources.base import BOARD_RUN_EVERY, Board, HarvestContext, RawJob, Source
from app.sources.boards import iter_boards
from app.sources.normalize import parse_datetime, parse_deadline, text_from_html


class Greenhouse(Source):
    name = "greenhouse"
    display_name = "Greenhouse company boards"
    homepage = "https://www.greenhouse.com"
    apply_capability = "prepare"
    complete_listing = True
    uses_boards = True
    run_every = BOARD_RUN_EVERY
    terms_note = "Official public Job Board API, intended for showing jobs on other sites."

    @staticmethod
    def board_url(token: str) -> str:
        return f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"

    @staticmethod
    def parse(board: Board, data: dict[str, Any]) -> list[RawJob]:
        jobs = []
        for j in data.get("jobs", []):
            meta = " ".join(
                str(v) for m in j.get("metadata") or []
                for v in (m.get("value") if isinstance(m.get("value"), list) else [])
            )  # fmt: skip
            jobs.append(
                RawJob(
                    external_id=str(j["id"]),
                    board=board.token,
                    url=j["absolute_url"],
                    apply_url=j["absolute_url"],
                    company=board.company or j.get("company_name", ""),
                    role=j["title"],
                    location=(j.get("location") or {}).get("name", ""),
                    job_type_hint=meta,
                    description=text_from_html(j.get("content", ""), unescape_first=True),
                    posted_at=parse_datetime(j.get("first_published") or j.get("updated_at")),
                    deadline=parse_deadline(j.get("application_deadline")),
                    raw={"departments": [d.get("name") for d in j.get("departments") or []]},
                )
            )
        return jobs

    async def discover(self, ctx: HarvestContext) -> AsyncIterator[RawJob]:
        async for board, data in iter_boards(ctx, self.board_url):
            for job in self.parse(board, data):
                yield job
