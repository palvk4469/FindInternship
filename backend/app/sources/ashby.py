"""Ashby public job board API: https://developers.ashbyhq.com/docs/public-job-posting-api"""

from collections.abc import AsyncIterator
from typing import Any

from app.sources.base import BOARD_RUN_EVERY, Board, HarvestContext, RawJob, Source
from app.sources.boards import iter_boards
from app.sources.normalize import parse_datetime

_WORKPLACE = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite"}
_TYPES = {"intern": "internship", "fulltime": "full_time", "parttime": "part_time",
          "contract": "contract", "temporary": "contract"}  # fmt: skip


class Ashby(Source):
    name = "ashby"
    display_name = "Ashby company boards"
    homepage = "https://www.ashbyhq.com"
    apply_capability = "prepare"
    complete_listing = True
    uses_boards = True
    run_every = BOARD_RUN_EVERY
    terms_note = "Official public job posting API, intended for showing jobs on other sites."

    @staticmethod
    def board_url(token: str) -> str:
        return f"https://api.ashbyhq.com/posting-api/job-board/{token}?includeCompensation=true"

    @staticmethod
    def parse(board: Board, data: dict[str, Any]) -> list[RawJob]:
        jobs = []
        for j in data.get("jobs", []):
            if j.get("isListed") is False:
                continue
            locations = [j.get("location", "")] + [
                s.get("location", "") for s in j.get("secondaryLocations") or []
            ]
            workplace = _WORKPLACE.get((j.get("workplaceType") or "").lower(), "")
            if not workplace and j.get("isRemote"):
                workplace = "remote"
            comp = j.get("compensation") or {}
            jobs.append(
                RawJob(
                    external_id=j["id"],
                    board=board.token,
                    url=j["jobUrl"],
                    apply_url=j.get("applyUrl") or j["jobUrl"],
                    company=board.company,
                    role=j["title"],
                    location=", ".join(loc for loc in locations if loc),
                    workplace=workplace,
                    job_type=_TYPES.get((j.get("employmentType") or "").lower(), ""),
                    stipend_text=comp.get("compensationTierSummary") or "",
                    description=(j.get("descriptionPlain") or "")[:20_000],
                    posted_at=parse_datetime(j.get("publishedAt")),
                    raw={"team": j.get("team", ""), "department": j.get("department", "")},
                )
            )
        return jobs

    async def discover(self, ctx: HarvestContext) -> AsyncIterator[RawJob]:
        async for board, data in iter_boards(ctx, self.board_url):
            for job in self.parse(board, data):
                yield job
