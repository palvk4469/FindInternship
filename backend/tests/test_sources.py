import asyncio
import json
import time

import httpx
import pytest

from app.sources import SOURCES, Board, HarvestContext
from app.sources.careerlift import parse_detail, parse_listing
from app.sources.fetch import BlockedError, HttpFetcher, SourceError
from app.sources.greenhouse import Greenhouse
from app.sources.internshala import Internshala
from app.sources.internshala import parse_listing as internshala_listing
from app.sources.lever import Lever
from tests.sources_helpers import default_routes, fixture, make_fetcher


def test_greenhouse_parser() -> None:
    jobs = Greenhouse.parse(
        Board("examplecorp", "Example"), json.loads(fixture("greenhouse/board.json"))
    )
    intern = next(j for j in jobs if "Intern" in j.role)
    assert intern.external_id == "9000000001" and intern.company == "Example"
    assert "Python" in intern.description and "&lt;" not in intern.description
    assert intern.posted_at is not None


def test_greenhouse_metadata_of_any_shape() -> None:
    job = {"id": 1, "absolute_url": "https://example.com/1", "title": "SWE Intern",
           "content": "", "location": {"name": "Bengaluru"},
           "metadata": [{"value": True}, {"value": None}, {"value": "Remote"},
                        {"value": ["Engineering", "Internship"]}]}  # fmt: skip
    [parsed] = Greenhouse.parse(Board("examplecorp", "Example"), {"jobs": [job]})
    assert parsed.role == "SWE Intern"


def test_lever_parser() -> None:
    jobs = Lever.parse(Board("cred", "CRED"), json.loads(fixture("lever/postings.json")))
    intern = next(j for j in jobs if j.role == "Data Science Intern")
    assert intern.workplace == "remote" and intern.job_type_hint == "Intern"
    assert intern.apply_url.endswith("/apply")


def test_careerlift_listing_and_detail() -> None:
    cards = parse_listing(fixture("careerlift/jobs.html"))
    assert len(cards) == 5 and len({c["slug"] for c in cards}) == 5  # chunk-split + deduped
    card = next(c for c in cards if c["slug"].startswith("acadza"))
    job = parse_detail(card["slug"], fixture(f"careerlift/{card['slug']}.html"), card)
    assert job is not None
    assert (
        job.apply_url == "mailto:recruiter@example.com"
    )  # not support@carrerlift.in, not share links
    assert (job.stipend_min, job.job_type, job.workplace) == (25000, "internship", "remote")
    assert job.deadline is not None


def test_internshala_listing() -> None:
    jobs = internshala_listing(fixture("internshala/listing.html"))
    assert len(jobs) == 3
    first = jobs[0]
    assert first.company == "Example Company 1" and first.role == "Administration"
    assert first.workplace == "hybrid" and first.stipend_text == "₹ 8,000 - 12,500 /month"
    assert first.duration_months == 6 and "MS-Excel" in first.skills
    assert first.url.startswith("https://internshala.com/internship/detail/")
    assert all(j.job_type == "internship" for j in jobs)


async def test_internshala_respects_robots() -> None:
    log: list[str] = []
    source = Internshala(paths=("/internships/?page=2",))
    async with make_fetcher(log=log) as fetcher:
        with pytest.raises(BlockedError):
            async for _ in source.discover(HarvestContext(fetcher=fetcher)):
                pass
    assert all("?page" not in url for url in log)  # the disallowed page was never requested


async def test_careerlift_skips_known_details() -> None:
    log: list[str] = []
    async with make_fetcher(log=log) as fetcher:
        cards = parse_listing(fixture("careerlift/jobs.html"))
        ctx = HarvestContext(fetcher=fetcher, known_ids={c["slug"] for c in cards})
        jobs = [j async for j in SOURCES["careerlift"].discover(ctx)]
    assert all(j.touch_only for j in jobs)
    assert not [u for u in log if "/jobs/" in u]  # no detail pages fetched


async def test_bot_challenge_is_blocked() -> None:
    challenge = "<html><title>Vercel Security Checkpoint</title></html>"
    async with make_fetcher(default_routes({"carrerlift.in/jobs": challenge})) as fetcher:
        with pytest.raises(BlockedError):
            async for _ in SOURCES["careerlift"].discover(HarvestContext(fetcher=fetcher)):
                pass


def test_careerlift_listing_when_cards_start_with_another_key() -> None:
    """In December 2026 Careerlift's cards began with "dedupe_key" instead of "slug"."""
    import json

    card = {"dedupe_key": "acme|intern", "job_hash": "ab12", "slug": "acme-intern-remote-ab12",
            "company": "Acme", "role": "Intern", "location": "Remote", "stipend": "10k",
            "job_type": "Internship"}  # fmt: skip
    text = '46:["$","$L47",null,{"entries":[{"kind":"job","job":' + json.dumps(card) + "}]}]"
    html = f"<script>self.__next_f.push([1,{json.dumps(text)}])</script>"
    cards = parse_listing(html)
    assert [c["slug"] for c in cards] == ["acme-intern-remote-ab12"]
    assert cards[0]["company"] == "Acme"


async def test_a_stalled_request_gives_up_at_the_deadline() -> None:
    """A server that never finishes answering must not hold the harvest: the whole request is
    capped, not just each read."""

    async def stall(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(3600)
        raise AssertionError("unreachable")

    fetcher = HttpFetcher(
        min_interval=0, timeout=0.05, max_retries=0, transport=httpx.MockTransport(stall)
    )
    async with fetcher:
        started = time.monotonic()
        with pytest.raises(SourceError, match="no answer"):
            await fetcher.get_json("https://boards-api.greenhouse.io/v1/boards/acme/jobs")
    assert time.monotonic() - started < 2
