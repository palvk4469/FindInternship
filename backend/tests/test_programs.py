"""The programs list: validated data, nothing stale, reminders only for known months."""

from datetime import date, timedelta

import pytest
from httpx import AsyncClient

from app.services import programs
from app.services.mail import MemoryTransport


def test_the_shipped_file_is_valid_and_every_program_has_an_official_link() -> None:
    data = programs.load()
    assert data.programs and len({p.id for p in data.programs}) == len(data.programs)
    for p in data.programs:
        assert str(p.url).startswith("https://"), p.id
        assert p.last_verified <= date.today(), p.id
        assert p.eligibility and p.stipend and p.applications, p.id


def test_outreachy_facts_match_its_site() -> None:
    outreachy = next(p for p in programs.load().programs if p.id == "outreachy")
    assert "$7,000" in outreachy.stipend and outreachy.open_months == [2, 8]
    assert "under-representation" in outreachy.eligibility  # not "any student"


def test_stale_programs_are_hidden() -> None:
    today = date.today()
    assert programs.current(today)
    assert programs.current(today + timedelta(days=366 + 10)) == []


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (date(2026, 7, 25), {"outreachy"}),  # applications open in early August
        (date(2026, 8, 20), set()),  # the August start has passed: we don't claim it's open
        (date(2026, 1, 20), {"outreachy"}),  # early February
        (date(2026, 11, 5), {"srfp"}),  # its applications run November to January
        (date(2027, 2, 10), {"gsoc"}),  # contributor applications in March
        (date(2026, 4, 1), set()),
    ],
)
def test_reminders_only_for_a_known_month(today: date, expected: set[str]) -> None:
    assert {p.id for p in programs.opening_soon(today, days=30)} == expected


def test_a_program_with_unknown_months_never_gets_a_reminder() -> None:
    unknown = {p.id for p in programs.load().programs if not p.open_months}
    assert {"mlh-fellowship", "lfx-mentorship"} <= unknown
    for day in range(1, 366, 7):
        soon = {p.id for p in programs.opening_soon(date(2026, 1, 1) + timedelta(days=day))}
        assert not soon & unknown


async def test_public_endpoint(client: AsyncClient) -> None:
    resp = await client.get("/api/programs")
    assert resp.status_code == 200
    body = resp.json()
    assert {p["id"] for p in body["programs"]} == {p.id for p in programs.load().programs}
    assert all(p["last_verified"] and p["url"].startswith("https://") for p in body["programs"])


async def test_digest_mentions_programs_but_never_sends_for_them_alone(
    user_client: AsyncClient, outbox: MemoryTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models import User
    from app.services.applying.digest import build_and_send
    from app.services.programs import Program

    soon = Program.model_validate(
        {"id": "demo", "name": "Demo Program", "url": "https://example.org/", "kind": "x",
         "what": "x", "eligibility": "x", "stipend": "x", "length": "x", "applications": "x",
         "open_months": [datetime.now(UTC).month], "last_verified": date.today().isoformat()}
    )  # fmt: skip
    monkeypatch.setattr("app.services.applying.digest.opening_programs", lambda _today: [soon])
    before = len(outbox.outbox)  # the sign-up code email is already there
    async with SessionLocal() as s:
        user = await s.scalar(select(User))
        assert user is not None
        # Nothing else to say: no email, even though a program is opening.
        assert not await build_and_send(s, user, datetime.now(UTC))
    assert len(outbox.outbox) == before


def test_the_digest_template_lists_programs() -> None:
    from app.services.mail import render

    text, html = render(
        "digest", name="Asha", actions=[], matches=[], sent=[], failed=[],
        programs=[{"name": "Demo Program", "url": "https://example.org/"}],
    )  # fmt: skip
    assert "Demo Program: https://example.org/" in text
    assert 'href="https://example.org/"' in html and "open soon" in html
    text, _ = render("digest", name="Asha", actions=[], matches=[], sent=[], failed=[], programs=[])
    assert "open soon" not in text
