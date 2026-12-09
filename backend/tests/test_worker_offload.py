import asyncio
from typing import Any

from arq.constants import default_queue_name
from pytest import MonkeyPatch

from app.api.admin import OFFLOAD_HEARTBEAT_KEY, OFFLOAD_QUEUE
from app.config import get_settings
from app.workers import main as worker


class FakeRedis:
    def __init__(self) -> None:
        self.keys: dict[str, str] = {}
        self.queued: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    async def exists(self, key: str) -> int:
        return int(key in self.keys)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.keys[key] = value

    async def delete(self, key: str) -> None:
        self.keys.pop(key, None)

    async def enqueue_job(self, name: str, *args: Any, **kwargs: Any) -> None:
        self.queued.append((name, args, kwargs))


async def test_main_worker_hands_heavy_jobs_to_an_online_offload_worker(
    monkeypatch: MonkeyPatch,
) -> None:
    ran: list[str] = []

    @worker.offloadable
    async def harvest_source(ctx: dict[str, Any], name: str) -> str:
        ran.append(name)
        return "ran"

    redis = FakeRedis()
    ctx = {"redis": redis}
    assert await harvest_source(ctx, "lever") == "ran"  # nobody to hand it to
    assert redis.queued == []

    await redis.set(OFFLOAD_HEARTBEAT_KEY, "now")
    assert await harvest_source(ctx, "lever") == "offloaded"
    assert ran == ["lever"]
    [(name, args, kwargs)] = redis.queued
    assert (name, args) == ("harvest_source", ("lever",))
    assert kwargs == {"_job_id": "offload:harvest_source:lever", "_queue_name": OFFLOAD_QUEUE}

    # The offload worker itself runs the job, whatever the heartbeat says.
    monkeypatch.setattr(get_settings(), "worker_role", "offload")
    assert await harvest_source(ctx, "ashby") == "ran"
    assert ran == ["lever", "ashby"]


async def test_offload_only_keeps_heavy_jobs_off_the_main_server(
    monkeypatch: MonkeyPatch,
) -> None:
    ran: list[str] = []

    @worker.offloadable
    async def harvest_due(ctx: dict[str, Any]) -> str:
        ran.append("harvest")
        return "ran"

    monkeypatch.setattr(get_settings(), "offload_only", True)
    redis = FakeRedis()
    ctx = {"redis": redis}
    assert await harvest_due(ctx) == "waiting for the offload worker"  # offline: it waits
    assert ran == [] and redis.queued == []
    await redis.set(OFFLOAD_HEARTBEAT_KEY, "now")
    assert await harvest_due(ctx) == "offloaded"  # back: handed over as usual
    monkeypatch.setattr(get_settings(), "worker_role", "offload")
    assert await harvest_due(ctx) == "ran"  # the offload worker itself still runs it
    assert ran == ["harvest"]


async def test_offload_worker_sends_matching_back_to_the_main_queue(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "worker_role", "offload")
    redis = FakeRedis()
    await worker._after_new_jobs({"redis": redis})
    assert redis.queued == [
        ("match_all", (), {"_job_id": "match_all:after-harvest", "_queue_name": default_queue_name})
    ]


async def test_heartbeat_starts_and_is_cleared_on_shutdown() -> None:
    redis = FakeRedis()
    ctx: dict[str, Any] = {"redis": redis}
    await worker.offload_startup(ctx)
    await asyncio.sleep(0)
    assert OFFLOAD_HEARTBEAT_KEY in redis.keys
    await worker.offload_shutdown(ctx)
    assert OFFLOAD_HEARTBEAT_KEY not in redis.keys


def test_offload_worker_only_takes_file_free_jobs() -> None:
    names = {f.__name__ for f in worker.OffloadWorkerSettings.functions}
    assert names == {
        "harvest_source", "harvest_due", "mine_boards", "signals_due", "mail_sync", "coding_due",
    }  # fmt: skip
    # Matching and what attaches students' files stay on the main server.
    assert not names & {"match_user", "match_all", "analyze_application", "dispatch", "digests"}
    assert worker.OffloadWorkerSettings.queue_name == OFFLOAD_QUEUE
    assert not hasattr(worker.OffloadWorkerSettings, "cron_jobs")


async def test_cleanup_interrupted_harvests_marks_only_stale_running() -> None:
    from datetime import UTC, datetime, timedelta

    from app.db import SessionLocal
    from app.models import HarvestRun, SourceState

    now = datetime.now(UTC)
    async with SessionLocal() as s:
        s.add(SourceState(name="greenhouse", last_run_at=now - timedelta(hours=1),
                          last_success_at=now - timedelta(hours=7)))  # fmt: skip
        stale = HarvestRun(
            source="greenhouse", status="running", started_at=now - timedelta(hours=1)
        )
        fresh = HarvestRun(source="ashby", status="running", started_at=now - timedelta(minutes=2))
        s.add_all([stale, fresh])
        await s.commit()
        stale_id, fresh_id = stale.id, fresh.id

    cleaned = await worker.cleanup_interrupted_harvests()
    assert cleaned == 1

    async with SessionLocal() as s:
        stale_after = await s.get(HarvestRun, stale_id)
        fresh_after = await s.get(HarvestRun, fresh_id)
        assert stale_after is not None and stale_after.status == "failed"
        assert fresh_after is not None and fresh_after.status == "running"
        state = await s.get(SourceState, "greenhouse")
        assert state is not None and state.last_run_at == state.last_success_at  # due again


async def test_sweep_clears_a_run_its_worker_left_behind() -> None:
    """A worker stopped right after a harvest began: no restart is needed to free the source."""
    from datetime import UTC, datetime, timedelta

    from app.db import SessionLocal
    from app.models import HarvestRun, SourceState

    now = datetime.now(UTC)
    async with SessionLocal() as s:
        s.add(SourceState(name="lever", last_run_at=now - timedelta(minutes=40),
                          last_success_at=now - timedelta(hours=7)))  # fmt: skip
        orphan = HarvestRun(
            source="lever", status="running", started_at=now - timedelta(minutes=40)
        )
        live = HarvestRun(source="ashby", status="running", started_at=now - timedelta(minutes=20))
        s.add_all([orphan, live])
        await s.commit()
        orphan_id, live_id = orphan.id, live.id

    result = await worker.sweep_jobs({})
    assert result["interrupted"] == 1

    async with SessionLocal() as s:
        assert (await s.get(HarvestRun, orphan_id)).status == "failed"  # type: ignore[union-attr]
        assert (await s.get(HarvestRun, live_id)).status == "running"  # type: ignore[union-attr]
        state = await s.get(SourceState, "lever")
        assert state is not None and state.last_run_at == state.last_success_at  # due again


async def test_a_run_cut_off_twice_waits_its_interval() -> None:
    """A source too big for the job timeout used to run again every hour, timing out each time
    while the small main server swapped and pages hung."""
    from datetime import UTC, datetime, timedelta

    from app.db import SessionLocal
    from app.models import HarvestRun, SourceState

    now = datetime.now(UTC)
    async with SessionLocal() as s:
        s.add(SourceState(name="greenhouse", last_run_at=now - timedelta(minutes=40),
                          last_success_at=now - timedelta(hours=7)))  # fmt: skip
        s.add(HarvestRun(source="greenhouse", status="failed", error=worker.INTERRUPTED,
                         started_at=now - timedelta(hours=2)))  # fmt: skip
        s.add(HarvestRun(source="greenhouse", status="running",
                         started_at=now - timedelta(minutes=40)))  # fmt: skip
        await s.commit()

    assert (await worker.sweep_jobs({}))["interrupted"] == 1
    async with SessionLocal() as s:
        state = await s.get(SourceState, "greenhouse")
        assert state is not None and state.last_run_at > now - timedelta(hours=1)  # not due


async def test_heartbeat_survives_a_failed_write() -> None:
    """One Redis timeout used to end the heartbeat for good, so the main server ran every heavy
    job itself until the offload worker restarted."""

    class FlakyRedis(FakeRedis):
        calls = 0

        async def set(self, key: str, value: str, ex: int | None = None) -> None:
            self.calls += 1
            if self.calls == 1:
                raise ConnectionError("timed out")
            await super().set(key, value, ex)

    redis = FlakyRedis()
    beat = asyncio.create_task(worker._beat(redis, every=0.01))  # type: ignore[arg-type]
    for _ in range(50):
        await asyncio.sleep(0.01)
        if OFFLOAD_HEARTBEAT_KEY in redis.keys:
            break
    beat.cancel()
    assert OFFLOAD_HEARTBEAT_KEY in redis.keys and redis.calls >= 2
