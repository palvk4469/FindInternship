"""Finding company boards: recognise careers links, check them, queue them, track in one click."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.db import SessionLocal
from app.models import BoardSuggestion, CompanyBoard
from app.services import discovery
from app.services.mail import MemoryTransport
from tests.conftest import signup_verified
from tests.matching_helpers import make_job
from tests.sources_helpers import default_routes, make_fetcher
from tests.test_applications import add_jobs


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://boards.greenhouse.io/stripe", ("greenhouse", "stripe")),
        ("https://job-boards.eu.greenhouse.io/deliveryhero/jobs/123", ("greenhouse", "deliveryhero")),
        ("https://boards.greenhouse.io/embed/job_board?for=razorpay", ("greenhouse", "razorpay")),
        ("https://boards-api.greenhouse.io/v1/boards/figma/jobs", ("greenhouse", "figma")),
        ("https://jobs.lever.co/cred/abc-123/apply", ("lever", "cred")),
        ("https://jobs.eu.lever.co/zalando", ("lever", "zalando")),
        ("https://jobs.ashbyhq.com/notion/xyz", ("ashby", "notion")),
        ("https://jobs.smartrecruiters.com/Bosch/744000", ("smartrecruiters", "Bosch")),
        ("https://acme.recruitee.com/o/intern", ("recruitee", "acme")),
        ("https://NVIDIA.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite/job/x",
         ("workday", "nvidia.wd5/NVIDIAExternalCareerSite")),
        ("https://salesforce.wd12.myworkdayjobs.com/External_Career_Site",
         ("workday", "salesforce.wd12/External_Career_Site")),
        ("https://careers.example.com/jobs", None),
        ("https://boards.greenhouse.io/embed", None),
    ],
)  # fmt: skip
def test_detect(url: str, expected: tuple[str, str] | None) -> None:
    assert discovery.detect(url) == expected


def test_guess_tokens() -> None:
    assert discovery.guess_tokens("Acme Labs Pvt Ltd") == ["acmelabs", "acme-labs", "acme"]
    assert discovery.guess_tokens("Zepto") == ["zepto"]
    assert discovery.guess_tokens("!!") == []


async def test_probe_counts_jobs() -> None:
    async with make_fetcher() as f:
        found = await discovery.probe(f, "greenhouse", "examplecorp")
    assert found.job_count == 3 and found.student_count >= 1


async def test_suggestion_check_and_one_click_track(
    client: AsyncClient, outbox: MemoryTransport, enqueued: list
) -> None:
    await signup_verified(client, outbox, "admin@example.com")  # first account: admin
    await client.post("/api/suggestions", json={
        "company": "Example Corp", "url": "https://boards.greenhouse.io/examplecorp"})  # fmt: skip
    await client.post("/api/suggestions", json={"company": "Nowhere Inc"})
    checks = [args[0] for name, args in enqueued if name == "check_suggestion"]
    assert len(checks) == 2

    nothing = default_routes({"greenhouse.io": 404, "lever.co": 404, "ashbyhq.com": 404})
    async with SessionLocal() as s, make_fetcher() as f:
        await discovery.check_suggestion(s, checks[0], fetcher=f)
    async with SessionLocal() as s, make_fetcher(nothing) as f:
        await discovery.check_suggestion(s, checks[1], fetcher=f)

    rows = {r["company"]: r for r in (await client.get("/api/suggestions")).json()}
    assert rows["Example Corp"]["provider"] == "greenhouse"
    assert rows["Example Corp"]["token"] == "examplecorp"
    assert rows["Example Corp"]["job_count"] == 3 and rows["Example Corp"]["checked_at"]
    assert (
        rows["Nowhere Inc"]["provider"] == ""
        and "No public job board" in (rows["Nowhere Inc"]["check_error"])
    )

    resp = await client.patch(f"/api/suggestions/{rows['Example Corp']['id']}",
                              json={"status": "added"})  # fmt: skip
    assert "Tracking Example Corp" in resp.json()["message"]
    assert ("harvest_source", ("greenhouse",)) in enqueued
    async with SessionLocal() as s:
        board = await s.scalar(select(CompanyBoard))
        assert board and (board.provider, board.token) == ("greenhouse", "examplecorp")
    rows = {r["company"]: r for r in (await client.get("/api/suggestions")).json()}
    assert rows["Example Corp"]["tracked"] and rows["Example Corp"]["status"] == "added"

    assert (
        await client.post(f"/api/suggestions/{rows['Nowhere Inc']['id']}/check")
    ).status_code == 202


async def test_mine_boards_from_portal_listings() -> None:
    await add_jobs(
        make_job(source="internshala", company="Acme", apply_url="https://jobs.lever.co/acme/123"),
        make_job(source="internshala", company="Beta", role="Data Intern",
                 description="Apply at https://boards.greenhouse.io/beta/jobs/9 today"),
        # Already tracked through its own source: not queued again.
        make_job(source="greenhouse", company="Gamma", role="Ops Intern",
                 apply_url="https://boards.greenhouse.io/gamma/jobs/1"),
    )  # fmt: skip
    async with SessionLocal() as s, make_fetcher() as f:
        assert await discovery.mine_boards(s, fetcher=f) == 2
    async with SessionLocal() as s:
        rows = list(await s.scalars(select(BoardSuggestion).order_by(BoardSuggestion.provider)))
        assert [(r.provider, r.token, r.origin, r.user_id) for r in rows] == [
            ("greenhouse", "beta", "discovered", None),
            ("lever", "acme", "discovered", None),
        ]
        assert all(r.job_count > 0 for r in rows)
    async with SessionLocal() as s, make_fetcher() as f:  # nothing new the second time
        assert await discovery.mine_boards(s, fetcher=f) == 0


async def test_workday_links_are_explained_not_read(
    client: AsyncClient, outbox: MemoryTransport, enqueued: list
) -> None:
    await signup_verified(client, outbox, "admin@example.com")
    link = "https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite"
    resp = await client.get("/api/boards/detect", params={"url": link})
    assert resp.status_code == 422 and "ethics" in resp.json()["detail"]
    await client.post("/api/suggestions", json={"company": "Nvidia", "url": link})
    (suggestion_id,) = [a[0] for n, a in enqueued if n == "check_suggestion"]
    log: list[str] = []
    async with SessionLocal() as s, make_fetcher(log=log) as f:
        await discovery.check_suggestion(s, suggestion_id, fetcher=f)
    assert log == []  # nothing was fetched
    (row,) = (await client.get("/api/suggestions")).json()
    assert row["provider"] == "" and "Workday" in row["check_error"]
