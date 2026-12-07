"""Workable public jobs widget API: https://apply.workable.com/api/v1/widget/accounts/<account>

This is the feed Workable offers for embedding a company's open jobs on other sites. It needs no
key, and apply.workable.com's robots.txt allows everything. One request per company returns
every open job with its description.
"""

from collections.abc import AsyncIterator
from typing import Any

from app.sources.base import BOARD_RUN_EVERY, Board, HarvestContext, RawJob, Source
from app.sources.boards import iter_boards
from app.sources.normalize import parse_datetime, text_from_html


def _place(job: dict[str, Any]) -> str:
    for loc in job.get("locations") or []:
        if isinstance(loc, dict) and not loc.get("hidden"):
            parts = (loc.get("city"), loc.get("region"), loc.get("country"))
            if any(parts):
                return ", ".join(p for p in parts if p)
    return ", ".join(p for p in (job.get("city"), job.get("state"), job.get("country")) if p)


class Workable(Source):
    name = "workable"
    display_name = "Workable company boards"
    homepage = "https://www.workable.com"
    apply_capability = "prepare"
    complete_listing = True
    uses_boards = True
    run_every = BOARD_RUN_EVERY
    terms_note = "Public jobs widget API, which Workable offers for showing jobs on other sites."

    @staticmethod
    def board_url(token: str) -> str:
        return f"https://apply.workable.com/api/v1/widget/accounts/{token}?details=true"

    @staticmethod
    def parse(board: Board, data: dict[str, Any]) -> list[RawJob]:
        company = board.company or str(data.get("name") or "")
        jobs = []
        for j in data.get("jobs") or []:
            if not isinstance(j, dict) or not j.get("shortcode") or not j.get("title"):
                continue
            url = j.get("url") or f"https://apply.workable.com/j/{j['shortcode']}"
            jobs.append(
                RawJob(
                    external_id=str(j["shortcode"]),
                    board=board.token,
                    url=url,
                    apply_url=j.get("application_url") or url,
                    company=company,
                    role=j["title"],
                    location=_place(j),
                    workplace="remote" if j.get("telecommuting") else "",
                    job_type_hint=" ".join(
                        str(j.get(k) or "") for k in ("employment_type", "experience")
                    ).strip(),
                    description=text_from_html(j.get("description") or "")[:20_000],
                    posted_at=parse_datetime(j.get("published_on") or j.get("created_at")),
                    raw={
                        "department": j.get("department") or "",
                        "function": j.get("function") or "",
                    },
                )
            )
        return jobs

    async def discover(self, ctx: HarvestContext) -> AsyncIterator[RawJob]:
        async for board, data in iter_boards(ctx, self.board_url):
            for job in self.parse(board, data if isinstance(data, dict) else {}):
                yield job
