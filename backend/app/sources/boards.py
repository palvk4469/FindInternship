from collections.abc import AsyncIterator, Callable
from typing import Any

from app.sources.base import Board, HarvestContext
from app.sources.fetch import BlockedError, SourceError


def board_jobs(data: Any) -> list[Any]:
    """The list of jobs in a board API response, whichever provider it came from."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("jobs", "offers", "content"):  # Greenhouse/Ashby, Recruitee, SmartRecruiters
            if isinstance(data.get(key), list):
                return list(data[key])
    return []


def board_company(jobs: list[Any]) -> str:
    """The company name a board's jobs give, if any."""
    first = jobs[0] if jobs and isinstance(jobs[0], dict) else {}
    nested = first.get("company")
    return str(
        first.get("company_name") or (nested.get("name") if isinstance(nested, dict) else "") or ""
    )


async def iter_boards(
    ctx: HarvestContext, url_for: Callable[[str], str]
) -> AsyncIterator[tuple[Board, Any]]:
    """Fetch each company board; one broken board doesn't stop the others."""
    for board in ctx.boards:
        try:
            data = await ctx.fetcher.get_json(url_for(board.token))
        except BlockedError:
            raise
        except SourceError as exc:
            ctx.board_errors[board.token] = str(exc)[:500]
            continue
        ctx.completed_boards.add(board.token)
        ctx.board_counts[board.token] = len(board_jobs(data))
        yield board, data
