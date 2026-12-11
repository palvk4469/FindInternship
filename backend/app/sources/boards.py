from collections.abc import AsyncIterator, Callable
from typing import Any

from app.sources.base import Board, HarvestContext
from app.sources.fetch import BlockedError, SourceError, UnreachableError

# Boards in a row that get no answer before a run stops: each has already been retried for
# minutes, so two mean the provider is down or unreachable from this server.
UNREACHABLE_STOP = 2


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
    """Fetch each company board; one broken board doesn't stop the others. But when boards in a
    row get no answer at all, the provider can't be reached from this server: stop, so the run
    ends (and the source waits) instead of spending minutes of retries on every board."""
    unreachable = 0
    for board in ctx.boards:
        try:
            data = await ctx.fetcher.get_json(url_for(board.token))
        except BlockedError:
            raise
        except UnreachableError as exc:
            ctx.board_errors[board.token] = str(exc)[:500]
            unreachable += 1
            if unreachable >= UNREACHABLE_STOP:
                raise SourceError(
                    f"{exc} ({unreachable} boards in a row); stopped this run"
                ) from exc
            continue
        except SourceError as exc:
            ctx.board_errors[board.token] = str(exc)[:500]
            unreachable = 0
            continue
        unreachable = 0
        ctx.completed_boards.add(board.token)
        ctx.board_counts[board.token] = len(board_jobs(data))
        yield board, data
