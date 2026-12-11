"""A provider that stops answering ends the run in minutes, not at the job timeout."""

from typing import Any

import pytest

from app.sources.base import Board, HarvestContext
from app.sources.boards import UNREACHABLE_STOP, iter_boards
from app.sources.fetch import SourceError, UnreachableError


class StubFetcher:
    def __init__(self, dead: set[str]) -> None:
        self.dead, self.asked = dead, []  # type: ignore[var-annotated]

    async def get_json(self, url: str) -> Any:
        self.asked.append(url)
        if url in self.dead or "*" in self.dead:
            raise UnreachableError("Network error for boards.example: no answer in 60s")
        return {"jobs": [{"id": 1}]}


def ctx_for(fetcher: StubFetcher, tokens: list[str]) -> HarvestContext:
    return HarvestContext(fetcher=fetcher, boards=[Board(t, t) for t in tokens])  # type: ignore[arg-type]


async def test_a_dead_provider_stops_the_run() -> None:
    fetcher = StubFetcher({"*"})
    ctx = ctx_for(fetcher, [f"b{i}" for i in range(199)])
    with pytest.raises(SourceError, match="stopped this run"):
        async for _ in iter_boards(ctx, lambda t: t):
            pass
    assert len(fetcher.asked) == UNREACHABLE_STOP  # not all 199


async def test_one_dead_board_among_live_ones_is_skipped() -> None:
    fetcher = StubFetcher({"b1", "b3"})  # never two in a row
    ctx = ctx_for(fetcher, ["b0", "b1", "b2", "b3", "b4"])
    read = [board.token async for board, _ in iter_boards(ctx, lambda t: t)]
    assert read == ["b0", "b2", "b4"] and set(ctx.board_errors) == {"b1", "b3"}
