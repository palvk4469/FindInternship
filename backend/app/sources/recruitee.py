"""Recruitee public Careers Site API: https://docs.recruitee.com/reference/offers

`https://<company>.recruitee.com/api/offers/` lists every published job with its description,
for companies' own career sites. No key is needed. The recruiting mailbox address it includes is
not stored.
"""

from collections.abc import AsyncIterator
from typing import Any

from app.sources.base import BOARD_RUN_EVERY, Board, HarvestContext, RawJob, Source
from app.sources.boards import iter_boards
from app.sources.normalize import parse_datetime, parse_deadline, text_from_html

_TYPES = {"internship": "internship", "fulltime": "full_time", "parttime": "part_time",
          "contract": "contract", "freelance": "contract", "traineeship": "internship"}  # fmt: skip


def _job_type(code: str) -> str:
    """Codes look like `fulltime_permanent`, `internship` or `parttime_fixed_term`."""
    return _TYPES.get(code.split("_", 1)[0], "") if code else ""


class Recruitee(Source):
    name = "recruitee"
    display_name = "Recruitee company boards"
    homepage = "https://recruitee.com"
    apply_capability = "prepare"
    complete_listing = True
    uses_boards = True
    run_every = BOARD_RUN_EVERY
    terms_note = "Public Careers Site API that companies use for their own career pages."

    @staticmethod
    def board_url(token: str) -> str:
        return f"https://{token}.recruitee.com/api/offers/"

    @staticmethod
    def parse(board: Board, data: dict[str, Any]) -> list[RawJob]:
        jobs = []
        for o in data.get("offers", []):
            if not isinstance(o, dict) or o.get("status", "published") != "published":
                continue
            url = o.get("careers_url") or ""
            if not url:
                continue
            workplace = "remote" if o.get("remote") else "hybrid" if o.get("hybrid") else ""
            if not workplace and o.get("on_site"):
                workplace = "onsite"
            description = "\n\n".join(
                text_from_html(o.get(key) or "") for key in ("description", "requirements")
            ).strip()
            jobs.append(
                RawJob(
                    external_id=str(o["id"]),
                    board=board.token,
                    url=url,
                    apply_url=o.get("careers_apply_url") or url,
                    company=o.get("company_name") or board.company,
                    role=o.get("title", ""),
                    location=o.get("location")
                    or ", ".join(p for p in (o.get("city"), o.get("country")) if p),
                    workplace=workplace,
                    job_type=_job_type(o.get("employment_type_code") or ""),
                    job_type_hint=o.get("employment_type_code") or "",
                    description=description[:20_000],
                    posted_at=parse_datetime(o.get("published_at")),
                    deadline=parse_deadline(o.get("close_at")),
                    raw={
                        "department": o.get("department") or "",
                        "experience": o.get("experience_code") or "",
                    },
                )  # fmt: skip
            )
        return jobs

    async def discover(self, ctx: HarvestContext) -> AsyncIterator[RawJob]:
        async for board, data in iter_boards(ctx, self.board_url):
            for job in self.parse(board, data):
                yield job
