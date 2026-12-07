"""Breezy HR public careers feed: https://<company>.breezy.hr/json

The JSON feed is what Breezy offers companies for listing their jobs on their own sites; it
needs no key and the career sites' robots.txt allows it. The feed has no descriptions, so the
public job page is read once, only for postings FindIntern hasn't seen.
"""

from collections.abc import AsyncIterator
from typing import Any

from selectolax.lexbor import LexborHTMLParser

from app.sources.base import BOARD_RUN_EVERY, Board, HarvestContext, RawJob, Source
from app.sources.fetch import BlockedError, SourceError
from app.sources.normalize import parse_datetime

DETAILS_PER_RUN = 60


def description_from_page(html: str) -> str:
    node = LexborHTMLParser(html).css_first(".description")
    return node.text(separator="\n", strip=True)[:20_000] if node else ""


def _place(job: dict[str, Any]) -> tuple[str, str]:
    loc = job.get("location") or {}
    place = str(loc.get("name") or "") if isinstance(loc, dict) else ""
    country = (loc.get("country") or {}).get("name", "") if isinstance(loc, dict) else ""
    if country and country not in place:
        place = ", ".join(p for p in (place, country) if p)
    remote = isinstance(loc, dict) and bool(loc.get("is_remote"))
    return place, "remote" if remote else ""


def parse_job(board: Board, job: dict[str, Any], description: str = "") -> RawJob:
    place, workplace = _place(job)
    url = str(job.get("url") or f"https://{board.token}.breezy.hr/")
    company = (job.get("company") or {}).get("name") if isinstance(job.get("company"), dict) else ""
    return RawJob(
        external_id=str(job["id"]),
        board=board.token,
        url=url,
        apply_url=f"{url.rstrip('/')}/apply" if "/p/" in url else url,
        company=board.company or str(company or ""),
        role=str(job.get("name") or ""),
        location=place,
        workplace=workplace,
        job_type_hint=str((job.get("type") or {}).get("name", "")),
        stipend_text=str(job.get("salary") or ""),
        description=description,
        posted_at=parse_datetime(job.get("published_date")),
        raw={"department": job.get("department") or ""},
    )


class Breezy(Source):
    name = "breezy"
    display_name = "Breezy HR company boards"
    homepage = "https://breezy.hr"
    apply_capability = "prepare"
    complete_listing = True
    uses_boards = True
    run_every = BOARD_RUN_EVERY
    terms_note = (
        "Public careers feed that Breezy offers for listing jobs on other sites; robots.txt "
        "allows it. Job pages are read only for new postings."
    )

    @staticmethod
    def board_url(token: str) -> str:
        return f"https://{token}.breezy.hr/json"

    async def discover(self, ctx: HarvestContext) -> AsyncIterator[RawJob]:
        details = 0
        for board in ctx.boards:
            try:
                data = await ctx.fetcher.get_json(self.board_url(board.token))
            except BlockedError:
                raise
            except SourceError as exc:
                ctx.board_errors[board.token] = str(exc)[:500]
                continue
            jobs = (
                [j for j in data if isinstance(j, dict) and j.get("id")]
                if isinstance(data, list)
                else []
            )
            ctx.completed_boards.add(board.token)
            ctx.board_counts[board.token] = len(jobs)
            for job in jobs:
                external_id = str(job["id"])
                if external_id in ctx.known_ids:
                    yield RawJob(external_id=external_id, url=str(job.get("url") or ""),
                                 company=board.company, role="", touch_only=True)  # fmt: skip
                    continue
                if details >= DETAILS_PER_RUN:
                    continue  # picked up on the next run
                description = ""
                if job.get("url"):
                    try:
                        description = description_from_page(await ctx.fetcher.get_html(job["url"]))
                    except BlockedError:
                        raise
                    except SourceError:
                        pass
                details += 1
                yield parse_job(board, job, description)
