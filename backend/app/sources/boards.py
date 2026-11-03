from collections.abc import AsyncIterator, Callable
from typing import Any

from app.sources.base import Board, HarvestContext
from app.sources.fetch import BlockedError, SourceError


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
        jobs = data if isinstance(data, list) else data.get("jobs", [])
        ctx.board_counts[board.token] = len(jobs)
        yield board, data
