"""Workable and Breezy HR company boards, and Careerlift staying paused."""

import json

from app.db import SessionLocal
from app.models import SourceState
from app.services.discovery import detect, probe
from app.services.harvest import is_due
from app.sources import SOURCES
from app.sources.base import Board
from tests.sources_helpers import fixture, make_fetcher
from tests.test_harvest import NOW, add_board, harvest, jobs


def test_workable_parser() -> None:
    data = json.loads(fixture("workable/board.json"))
    intern, sales = SOURCES["workable"].parse(Board("examplelabs", ""), data)  # type: ignore[attr-defined]
    assert intern.company == "Example Labs" and intern.external_id == "AB12CD34EF"
    assert intern.location == "Bengaluru, Karnataka, India"
    assert intern.apply_url.endswith("/apply") and "Python" in intern.description
    assert "<strong>" not in intern.description and intern.posted_at is not None
    assert sales.workplace == "remote" and sales.location == "Germany"


async def test_workable_harvest() -> None:
    await add_board("workable", "examplelabs", "Example Labs")
    run = await harvest("workable")
    assert (run.status, run.found, run.new) == ("ok", 2, 2)
    intern = next(j for j in await jobs() if "Intern" in j.role)
    assert intern.job_type == "internship" and intern.city == "bangalore"


async def test_breezy_reads_new_job_pages_only() -> None:
    await add_board("breezy", "examplebreezy", "")
    log: list[str] = []
    async with SessionLocal() as s, make_fetcher(log=log) as fetcher:
        from app.services.harvest import run_source

        run = await run_source(s, "breezy", fetcher=fetcher, now=NOW)
    assert (run.status, run.found, run.new) == ("ok", 2, 2)
    analyst = next(j for j in await jobs() if "Analyst" in j.role)
    assert analyst.company == "Example Breezy" and analyst.job_type == "internship"
    assert "SQL and Python" in analyst.description and analyst.city == "pune"
    assert analyst.apply_url.endswith("/apply")
    remote = next(j for j in await jobs() if "Backend" in j.role)
    assert remote.workplace == "remote"

    log.clear()  # second run: the listing only, no job pages
    async with SessionLocal() as s, make_fetcher(log=log) as fetcher:
        from app.services.harvest import run_source

        run = await run_source(s, "breezy", fetcher=fetcher, now=NOW)
    assert run.new == 0 and not [u for u in log if "/p/" in u]


async def test_discovery_knows_the_new_boards() -> None:
    assert detect("https://apply.workable.com/huggingface/j/ABC123/") == ("workable", "huggingface")
    assert detect("https://acme.breezy.hr/p/123-intern") == ("breezy", "acme")
    async with make_fetcher() as fetcher:
        found = await probe(fetcher, "workable", "examplelabs")
        assert (found.company, found.job_count, found.india_count) == ("Example Labs", 2, 1)
        assert found.student_count == 1
        breezy = await probe(fetcher, "breezy", "examplebreezy")
        assert (breezy.company, breezy.job_count, breezy.india_count) == ("Example Breezy", 2, 2)


async def test_careerlift_is_paused_by_default() -> None:
    assert SOURCES["careerlift"].enabled_by_default is False
    await harvest("careerlift")  # an admin's manual run still works
    async with SessionLocal() as s:
        state = await s.get(SourceState, "careerlift")
        assert state is not None and state.enabled is False
        assert not is_due(SOURCES["careerlift"], state, NOW.replace(year=NOW.year + 1))
