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
