import asyncio

import pytest
from arq import Retry

from app.workers import main as worker


async def test_heavy_jobs_run_one_at_a_time() -> None:
    started = asyncio.Event()
    release = asyncio.Event()

    @worker.heavy
    async def slow(ctx: dict[str, object]) -> str:
        started.set()
        await release.wait()
        return "done"

    @worker.heavy
    async def other(ctx: dict[str, object]) -> str:
        return "other"

    first = asyncio.create_task(slow({}))
    await started.wait()
    with pytest.raises(Retry):  # comes back later instead of holding a worker slot
        await other({})
    release.set()
    assert await first == "done"
    assert await other({}) == "other"  # free again once the first one ends


async def test_heavy_slot_is_freed_after_an_error() -> None:
    @worker.heavy
    async def broken(ctx: dict[str, object]) -> None:
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        await broken({})
    assert worker._heavy_running is False


def test_harvests_and_matching_are_heavy_but_student_jobs_are_not() -> None:
    names = {f.__name__ for f in worker.WorkerSettings.functions}
    assert {"harvest_due", "match_user", "sync_coding_profile"} <= names
    for fn in (worker.harvest_due, worker.harvest_source, worker.match_all):
        assert getattr(fn, "heavy", False)
    for fn in (worker.match_user, worker.sync_coding_profile, worker.dispatch):
        assert not getattr(fn, "heavy", False)
