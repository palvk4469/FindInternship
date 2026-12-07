import asyncio
from types import SimpleNamespace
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


async def test_offload_worker_scores_and_hands_apply_and_alerts_back(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "worker_role", "offload")
    scored: list[str] = []

    async def fake_matching(session: Any, user: Any, llm: Any) -> Any:
        scored.append(str(user.id))
        return SimpleNamespace(passed=1, considered=2, llm_scored=0, error="")

    async def fake_get(model: Any, key: Any) -> Any:
        return SimpleNamespace(id=key, is_active=True)

    class FakeSession:
        get = staticmethod(fake_get)

        async def __aenter__(self) -> "FakeSession":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

    monkeypatch.setattr(worker, "SessionLocal", FakeSession)
    monkeypatch.setattr(worker, "run_matching", fake_matching)
    monkeypatch.setattr(worker, "get_matching_llm", lambda *_: None)
    redis = FakeRedis()
    uid = "00000000-0000-0000-0000-000000000001"
    result = await worker.match_user({"redis": redis}, uid)
    assert scored == [uid] and "main server" in result
    assert redis.queued == [
        ("apply_and_alert", (uid,),
         {"_job_id": f"apply_and_alert:{uid}", "_queue_name": default_queue_name})
    ]  # fmt: skip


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
        "harvest_source", "harvest_due", "mine_boards", "signals_due", "match_user", "match_all",
        "mail_sync", "coding_due",
    }  # fmt: skip
    # What attaches students' files stays on the main server.
    assert not names & {"apply_and_alert", "analyze_application", "dispatch", "digests"}
    assert worker.OffloadWorkerSettings.queue_name == OFFLOAD_QUEUE
    assert not hasattr(worker.OffloadWorkerSettings, "cron_jobs")
