"""A request hands its database connection back before a slow AI call, unless it has written."""

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from pydantic import BaseModel
from sqlalchemy import select

import app.api.matches
from app.db import _request_session, get_session, release_idle_connection
from app.models import HarvestRun, User
from tests.matching_helpers import make_job
from tests.test_matches_api import FakeLLM, match, seed, setup_student


async def test_release_ends_only_read_only_transactions() -> None:
    sessions = get_session()
    session = await anext(sessions)
    try:
        await session.scalar(select(User.id).limit(1))
        assert session.in_transaction()
        await release_idle_connection()
        assert not session.in_transaction()  # only read: the connection went back

        await session.scalar(select(User.id).limit(1))
        session.add(
            HarvestRun(source="release-test", status="running", started_at=datetime.now(UTC))
        )
        await release_idle_connection()
        assert session.in_transaction()  # a pending write is never committed early

        await session.flush()
        assert not session.new
        await release_idle_connection()
        assert session.in_transaction()  # nor a flushed one
        await session.rollback()

        await session.scalar(select(User.id).limit(1))
        await release_idle_connection()
        assert not session.in_transaction()  # the next transaction starts clean
    finally:
        await sessions.aclose()


async def test_release_does_nothing_outside_a_request() -> None:
    token = _request_session.set(None)
    try:
        await release_idle_connection()
    finally:
        _request_session.reset(token)


class ReleasingLLM(FakeLLM):
    """Like the real providers: give the connection back before the (slow) call."""

    seen: list[tuple[bool, bool]] = []

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        await release_idle_connection()
        session = _request_session.get()
        self.seen.append((session is not None, bool(session and session.in_transaction())))
        return await super().generate_json(system=system, prompt=prompt, schema=schema)


async def test_tailoring_holds_no_connection_during_the_ai_call(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await setup_student(user_client)
    await seed(make_job())
    await match(user)
    llm = ReleasingLLM()
    monkeypatch.setattr(app.api.matches, "get_llm", lambda settings: llm)
    m = (await user_client.get("/api/matches", params={"min_score": 0})).json()["items"][0]
    out = (await user_client.post(f"/api/matches/{m['id']}/tailor")).json()
    assert out["method"] == "llm:fake"  # tailoring still saves its result afterwards
    assert llm.seen and all(seen == (True, False) for seen in llm.seen)
