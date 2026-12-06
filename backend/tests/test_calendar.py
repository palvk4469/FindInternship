"""When things open: program reminders and company hiring history."""

from datetime import UTC, date, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select

from app.db import SessionLocal
from app.models import CompanyOpening, ProgramReminder, User
from app.services import openings
from app.services.mail import MemoryTransport
from app.services.programs import current, next_opening
from app.services.reminders import send_program_reminders
from tests.test_harvest import add_board, harvest


def program(pid: str):  # type: ignore[no-untyped-def]
    return next(p for p in current(date(2026, 12, 6)) if p.id == pid)


def test_next_opening_uses_the_first_month_of_a_run() -> None:
    srfp = program("srfp")  # November to January
    assert next_opening(srfp, date(2026, 10, 26)) == date(2026, 11, 1)
    assert next_opening(srfp, date(2026, 11, 20)) == date(2026, 11, 1)
    assert next_opening(srfp, date(2026, 12, 28)) is None  # January is the same opening
    assert next_opening(program("gsoc"), date(2027, 2, 25)) == date(2027, 3, 1)
    assert next_opening(program("gsoc"), date(2027, 2, 1)) is None
    assert next_opening(program("outreachy"), date(2027, 7, 30)) == date(2027, 8, 1)


def test_usually_opens() -> None:
    assert (
        openings.usually_opens([date(2025, 8, 1), date(2026, 1, 1), date(2026, 8, 1)]) == "August"
    )
    assert openings.usually_opens([date(2026, 8, 1)]) == ""
    both = [date(2025, 1, 1), date(2025, 8, 1), date(2026, 1, 1), date(2026, 8, 1)]
    assert openings.usually_opens(both) == "January and August"


async def test_harvest_records_openings_once() -> None:
    await add_board("greenhouse", "examplecorp", "Example Corp")
    await harvest("greenhouse")
    await harvest("greenhouse", now=datetime(2026, 11, 3, 20, tzinfo=UTC))
    async with SessionLocal() as s:
        rows = list(await s.scalars(select(CompanyOpening)))
    assert [(r.company, r.internships) for r in rows] == [("Example Corp", 1)]


async def test_followed_company_shows_when_it_hires(user_client: AsyncClient) -> None:
    async with SessionLocal() as s:
        for month in (date(2025, 8, 1), date(2026, 8, 1), date(2026, 2, 1)):
            s.add(CompanyOpening(company_norm="acme", month=month, company="Acme", internships=3))
        await s.commit()
    watch = (await user_client.post("/api/watches", json={"company": "Acme"})).json()
    assert watch["usually_opens"] == "August"
    assert watch["history"] == ["2025-08", "2026-02", "2026-08"]


async def test_program_reminders(user_client: AsyncClient, outbox: MemoryTransport) -> None:
    programs = (await user_client.get("/api/programs")).json()["programs"]
    assert next(p for p in programs if p["id"] == "srfp")["open_months"] == [11, 12, 1]
    assert (await user_client.put("/api/programs/srfp/reminder")).status_code == 204
    assert (await user_client.put("/api/programs/srfp/reminder")).status_code == 204  # once
    assert (await user_client.put("/api/programs/mlh-fellowship/reminder")).status_code == 422
    assert (await user_client.put("/api/programs/nope/reminder")).status_code == 404
    assert (await user_client.get("/api/programs/reminders")).json() == ["srfp"]

    before = datetime(2027, 10, 27, 9, tzinfo=UTC)
    async with SessionLocal() as s:
        assert await send_program_reminders(s, before - timedelta(days=30)) == 0  # too early
    async with SessionLocal() as s:
        assert await send_program_reminders(s, before) == 1
    async with SessionLocal() as s:
        assert await send_program_reminders(s, before + timedelta(days=10)) == 0  # sent already
    [msg] = [m for m in outbox.outbox if "applications usually open" in m["Subject"]]
    assert msg["Subject"].startswith("Science Academies Summer Research Fellowship Programme")
    assert "November 2027" in msg.get_body(preferencelist=("plain",)).get_content()

    assert (await user_client.delete("/api/programs/srfp/reminder")).status_code == 204
    async with SessionLocal() as s:
        assert await s.scalar(select(ProgramReminder)) is None
        assert await s.scalar(select(User)) is not None


async def test_reminders_need_login(client: AsyncClient) -> None:
    assert (await client.put("/api/programs/gsoc/reminder")).status_code == 401
