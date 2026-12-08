import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

import app.services.harvest as harvest_service
from app.db import SessionLocal
from app.models import CompanyBoard, Job, SourceState
from app.services.harvest import is_due, run_source
from app.sources import SOURCES
from tests.sources_helpers import default_routes, fixture, make_fetcher

NOW = datetime(2026, 11, 3, 12, tzinfo=UTC)


async def add_board(provider: str, token: str, company: str) -> None:
    async with SessionLocal() as s:
        s.add(CompanyBoard(provider=provider, token=token, company=company))
        await s.commit()


async def harvest(name: str, routes=None, now: datetime = NOW):  # type: ignore[no-untyped-def]
    async with SessionLocal() as s, make_fetcher(routes) as fetcher:
        return await run_source(s, name, fetcher=fetcher, now=now)


async def jobs(**where: object) -> list[Job]:
    async with SessionLocal() as s:
        stmt = select(Job).filter_by(**where).order_by(Job.role)
        return list(await s.scalars(stmt))


async def test_harvest_is_idempotent() -> None:
    await add_board("greenhouse", "examplecorp", "Example Corp")
    run = await harvest("greenhouse")
    assert (run.status, run.found, run.new) == ("ok", 3, 3)
    intern = next(j for j in await jobs() if "Intern" in j.role)
    assert intern.job_type == "internship" and intern.city == "bangalore"
    assert intern.apply_kind == "ats_form" and intern.stipend_min == 50000

    again = await harvest("greenhouse", now=NOW + timedelta(hours=7))
    assert (again.new, again.updated) == (0, 0)
    async with SessionLocal() as s:
        assert await s.scalar(select(func.count()).select_from(Job)) == 3


async def test_missing_jobs_close_after_two_runs() -> None:
    await add_board("greenhouse", "examplecorp", "Example Corp")
    await harvest("greenhouse")
    empty = default_routes({"boards-api.greenhouse.io": {"jobs": []}})
    await harvest("greenhouse", empty, NOW + timedelta(hours=7))
    assert all(j.status == "open" for j in await jobs())  # one miss isn't enough
    run = await harvest("greenhouse", empty, NOW + timedelta(hours=14))
    assert run.closed == 3 and all(j.status == "closed" for j in await jobs())
    # Relisted later: reopened.
    await harvest("greenhouse", now=NOW + timedelta(hours=21))
    assert all(j.status == "open" for j in await jobs())


async def test_one_broken_board_does_not_close_others() -> None:
    await add_board("greenhouse", "examplecorp", "Example Corp")
    await add_board("greenhouse", "gone", "Gone Inc")
    await harvest("greenhouse")
    routes = default_routes({"boards/gone/": 404, "boards/examplecorp/": 500})
    run = await harvest("greenhouse", routes, NOW + timedelta(hours=7))
    run = await harvest("greenhouse", routes, NOW + timedelta(hours=14))
    assert run.status == "partial" and "gone" in run.error
    # examplecorp failed to load, so its jobs must not be treated as removed.
    assert all(j.status == "open" for j in await jobs(board="examplecorp"))
    async with SessionLocal() as s:
        board = await s.scalar(select(CompanyBoard).where(CompanyBoard.token == "gone"))
        assert board is not None and "Not found" in board.last_error


async def test_blocked_source_pauses() -> None:
    routes = default_routes({"internshala.com/internships": 403})
    run = await harvest("internshala", routes)
    assert run.status == "blocked"
    async with SessionLocal() as s:
        state = await s.get(SourceState, "internshala")
        assert state is not None and state.paused_until is not None
        assert not is_due(SOURCES["internshala"], state, NOW + timedelta(hours=13))
        assert is_due(SOURCES["internshala"], state, NOW + timedelta(hours=25))


async def test_cross_site_duplicates_are_linked() -> None:
    # The same Certa internship on Careerlift and on Certa's own Ashby board.
    ashby_job = {
        "id": "cert-1", "title": "Frontend Engineer - Internship", "location": "Remote",
        "isRemote": True, "employmentType": "Intern", "isListed": True,
        "jobUrl": "https://jobs.ashbyhq.com/Certa/cert-1",
        "applyUrl": "https://jobs.ashbyhq.com/Certa/cert-1/application",
        "publishedAt": "2026-10-30T10:00:00Z", "descriptionPlain": "React and TypeScript",
    }  # fmt: skip
    careerlift_detail = """<html><head><script type="application/ld+json">{"@type":"JobPosting",
      "title":"Frontend Engineer Intern","hiringOrganization":{"name":"Certa"},
      "employmentType":"INTERN","jobLocationType":"TELECOMMUTE","datePosted":"2026-11-01",
      "description":"React"}</script></head><body>
      <a href="https://jobs.ashbyhq.com/Certa/cert-1/application?utm_source=carrerlift">Apply</a>
      </body></html>"""
    await add_board("ashby", "Certa", "Certa")
    await harvest("ashby", default_routes({"api.ashbyhq.com": {"jobs": [ashby_job]}}))
    routes = default_routes({"certa-frontend-engineer-internship-remote": careerlift_detail})
    run = await harvest("careerlift", routes, NOW + timedelta(hours=1))
    assert run.duplicates == 1

    root = (await jobs(source="ashby"))[0]
    dup = next(j for j in await jobs(source="careerlift") if j.company == "Certa")
    assert dup.duplicate_of == root.id and root.duplicate_of is None

    # If the original listing closes, the duplicate takes over as the root.
    empty = default_routes({"api.ashbyhq.com": {"jobs": []}})
    await harvest("ashby", empty, NOW + timedelta(hours=7))
    await harvest("ashby", empty, NOW + timedelta(hours=14))
    dup = next(j for j in await jobs(source="careerlift") if j.company == "Certa")
    assert dup.duplicate_of is None


async def test_reposted_listing_is_a_duplicate() -> None:
    await harvest("internshala")
    original = (await jobs(source="internshala"))[0]
    # Same card, new id (a repost) on the next run.
    from tests.sources_helpers import fixture

    html = fixture("internshala/listing.html").replace(
        f'internshipId="{original.external_id}"', 'internshipId="99999999"'
    )
    run = await harvest("internshala", default_routes({"internshala.com/internships": html}),
                        NOW + timedelta(hours=13))  # fmt: skip
    assert run.new == 1 and run.duplicates == 1
    repost = (await jobs(external_id="99999999"))[0]
    assert repost.duplicate_of == original.id


async def test_deadline_expires_and_flags() -> None:
    await add_board("lever", "examplecorp", "Example Corp")
    await harvest("lever")
    intern = (await jobs(role="Data Science Intern"))[0]
    assert "fee_required" in intern.flags and intern.workplace == "remote"
    await harvest("careerlift", now=NOW)
    acadza = (await jobs(company="Acadza"))[0]
    assert "free_email_recruiter" not in acadza.flags  # fixture uses example.com
    await harvest("careerlift", now=datetime(2026, 12, 20, tzinfo=UTC))
    assert (await jobs(company="Acadza"))[0].status == "expired"


def test_shared_recruiter_email_is_not_a_duplicate() -> None:
    from app.services.dedupe import is_duplicate

    base = {"source": "careerlift", "company_norm": "bruno milano", "city": "delhi",
            "job_type": "full_time", "apply_key": "mailto:hr@brunomilano.example"}  # fmt: skip
    a = Job(role_norm="brand lead", canonical_key="a", **base)
    b = Job(role_norm="ecommerce growth lead", canonical_key="b", **base)
    c = Job(role_norm="brand lead", canonical_key="c", **{**base, "source": "internshala"})
    assert not is_duplicate(a, b)
    assert is_duplicate(a, c)


async def test_sweep_expires_and_closes_stale_jobs_for_every_source() -> None:
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models import Job
    from app.services.harvest import sweep_stale_jobs
    from tests.matching_helpers import make_job

    now = datetime.now(UTC)
    async with SessionLocal() as s:
        s.add_all([
            make_job(external_id="past-deadline", deadline=now - timedelta(hours=1), last_seen=now),
            make_job(external_id="not-seen", last_seen=now - timedelta(days=30)),
            make_job(external_id="fine", deadline=now + timedelta(days=3), last_seen=now),
            make_job(external_id="closed-already", status="closed", last_seen=now - timedelta(days=90)),
        ])  # fmt: skip
        await s.commit()
        assert await sweep_stale_jobs(s, now) == {"expired": 1, "closed": 1}
        statuses = dict((await s.execute(select(Job.external_id, Job.status))).all())
    assert statuses == {"past-deadline": "expired", "not-seen": "closed", "fine": "open",
                        "closed-already": "closed"}  # fmt: skip


def test_bare_date_deadline_lasts_the_whole_day() -> None:
    from app.sources.normalize import parse_deadline

    end = parse_deadline("2026-12-03")
    assert end is not None and (end.hour, end.minute) == (23, 59)
    assert parse_deadline("2026-12-03T10:00:00Z").hour == 10  # type: ignore[union-attr]


async def test_no_transaction_is_open_while_fetching_or_preparing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await add_board("greenhouse", "examplecorp", "Example Corp")
    seen: list[bool] = []
    prepared: list[bool] = []

    def route(request):  # type: ignore[no-untyped-def]
        seen.append(session.in_transaction())
        return default_routes()(request)

    real = harvest_service.job_fields

    def job_fields(source, raw):  # type: ignore[no-untyped-def]
        prepared.append(session.in_transaction())
        return real(source, raw)

    monkeypatch.setattr(harvest_service, "job_fields", job_fields)
    async with SessionLocal() as session, make_fetcher(route) as fetcher:
        run = await run_source(session, "greenhouse", fetcher=fetcher, now=NOW)
    assert run.status == "ok" and run.new == 3
    assert seen and not any(seen) and prepared and not any(prepared)


async def test_only_new_or_changed_listings_are_checked_for_duplicates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    checked: list[int] = []
    real = harvest_service.link_duplicates

    async def link_duplicates(session, jobs):  # type: ignore[no-untyped-def]
        checked.append(len(jobs))
        return await real(session, jobs)

    monkeypatch.setattr(harvest_service, "link_duplicates", link_duplicates)
    await add_board("greenhouse", "examplecorp", "Example Corp")
    await harvest("greenhouse")
    await harvest("greenhouse", now=NOW + timedelta(hours=2))  # nothing changed
    board = json.loads(fixture("greenhouse/board.json"))
    board["jobs"][0]["title"] += " (Remote)"
    await harvest("greenhouse", default_routes({"boards-api.greenhouse.io": board}),
                  NOW + timedelta(hours=4))  # fmt: skip
    assert checked == [3, 0, 1]


def test_a_solo_server_can_harvest_boards_less_often() -> None:
    """Without the offload worker, a small server may space out the hourly board sources."""
    state = SourceState(name="greenhouse", enabled=True, last_run_at=NOW)
    greenhouse = SOURCES["greenhouse"]
    assert is_due(greenhouse, state, NOW + timedelta(hours=1))
    assert not is_due(greenhouse, state, NOW + timedelta(hours=1), timedelta(hours=6))
    assert is_due(greenhouse, state, NOW + timedelta(hours=6), timedelta(hours=6))
    # Sources already slower than that keep their own interval.
    slow = SourceState(name="internshala", enabled=True, last_run_at=NOW)
    assert not is_due(SOURCES["internshala"], slow, NOW + timedelta(hours=6), timedelta(hours=6))
