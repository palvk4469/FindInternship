"""Hiring signals from funding news and the HN "Who is hiring?" thread."""

import json
from datetime import UTC, datetime, timedelta

import httpx
from httpx import AsyncClient
from sqlalchemy import select

from app.db import SessionLocal
from app.models import CompanySignal
from app.services import signals
from app.services.mail import MemoryTransport
from app.services.retention import purge
from app.services.signals.parse import FeedItem, company_from_subject, funding_signal, parse_feed
from app.sources.fetch import HttpFetcher
from tests.conftest import signup_verified
from tests.matching_helpers import make_job
from tests.sources_helpers import fixture

NOW = datetime(2026, 12, 6, 12, tzinfo=UTC)


def fetcher(blocked: set[str] | None = None, log: list[str] | None = None) -> HttpFetcher:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if log is not None:
            log.append(url)
        if url.endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nDisallow: /wp-admin/\n")
        if any(b in url for b in blocked or ()):
            return httpx.Response(403, text="")
        if "inc42" in url:
            return httpx.Response(200, text=fixture("signals/rss.xml"))
        if "yourstory" in url:
            return httpx.Response(200, text=fixture("signals/atom.xml"))
        if "techcrunch" in url:
            return httpx.Response(200, text="<html>not a feed")
        if "search_by_date" in url:
            return httpx.Response(200, json=json.loads(fixture("signals/hn_search.json")))
        if "/items/901" in url:
            return httpx.Response(200, json=json.loads(fixture("signals/hn_item.json")))
        return httpx.Response(404, text="")

    return HttpFetcher(min_interval=0, max_retries=0, transport=httpx.MockTransport(handler))


def test_headline_rules() -> None:
    def company(title: str) -> str | None:
        s = funding_signal(FeedItem(title, "https://x.example/a", NOW), "t", NOW)
        return s.company if s else None

    assert company("Inference startup Baseten raises $3B at $30B valuation") == "Baseten"
    assert company("Madhuri Dixit’s Son’s AI Startup Interlatent Secures Y Combinator Backing") == (
        "Interlatent"
    )
    assert company("Zepto raises $450 Mn") == "Zepto"
    assert company("T. Rowe Price raises $880M for late-stage startups") is None
    assert company("Peak XV Partners Closes $1.3 Bn Fund") is None
    assert company("Indian Startups Raised About $219 Mn This Week") is None
    assert company("Kedaara Capital Buys Stake In Mosaic Wellness") is None
    assert company("The long-awaited and much talked about thing raises $5M") is None
    assert company_from_subject("Agritech Startup DeHaat") == "DeHaat"


def test_feed_parsing() -> None:
    rss = parse_feed(fixture("signals/rss.xml"))
    assert len(rss) == 5 and rss[0].url == "https://news.example/acme-series-b"
    assert rss[0].published_at == datetime(2026, 12, 5, 4, 30, tzinfo=UTC)
    atom = parse_feed(fixture("signals/atom.xml"))
    assert atom[0].url == "https://atom.example/nimbus" and atom[0].published_at is not None


async def test_collect_saves_signals_once() -> None:
    log: list[str] = []
    async with SessionLocal() as s, fetcher(log=log) as f:
        run = await signals.collect(s, f, NOW)
    assert run.errors and "techcrunch" in run.errors  # a broken feed doesn't stop the others
    async with SessionLocal() as s:
        rows = {r.company: r for r in await s.scalars(select(CompanySignal))}
    assert set(rows) == {"Acme Labs", "Pixel Co", "Nimbus", "Robotics Co", "Worldly"}
    assert rows["Acme Labs"].amount == "$20 Mn" and rows["Pixel Co"].amount == "₹40 Cr"
    assert rows["Robotics Co"].kind == "hiring" and rows["Robotics Co"].details["student"]
    assert rows["Robotics Co"].url == "https://news.ycombinator.com/item?id=1001"
    assert rows["Worldly"].details["remote"] and not rows["Worldly"].details["student"]
    assert run.new == 5
    assert any(u.endswith("inc42.com/robots.txt") for u in log)  # feeds respect robots.txt

    async with SessionLocal() as s, fetcher() as f:
        again = await signals.collect(s, f, NOW + timedelta(hours=2))
    assert again.new == 0  # the same links aren't stored twice


async def test_blocked_feed_is_a_stop_not_a_retry() -> None:
    log: list[str] = []
    async with SessionLocal() as s, fetcher(blocked={"inc42.com/buzz"}, log=log) as f:
        run = await signals.collect(s, f, NOW)
    assert run.errors and "blocked" in run.errors["inc42"]
    assert sum("inc42.com/buzz" in u for u in log) == 1


async def test_hiring_now_and_job_badges(client: AsyncClient, outbox: MemoryTransport) -> None:
    async with SessionLocal() as s, fetcher() as f:
        await signals.collect(s, f, NOW)
    async with SessionLocal() as s:
        s.add(make_job(external_id="1", url="https://example.com/1", company="Acme Labs Pvt Ltd",
                       first_seen=datetime.now(UTC)))  # fmt: skip
        await s.commit()
    await signup_verified(client, outbox, "a@example.com")
    await client.post("/api/watches", json={"company": "Pixel Co"})

    rows = (await client.get("/api/signals", params={"days": 90})).json()
    assert rows[0]["company"] == "Acme Labs" and rows[0]["internships"] == 1  # roles open first
    assert rows[0]["tracked"] and rows[0]["signal"]["kind"] == "funding"
    assert rows[1]["company"] == "Robotics Co" and rows[1]["student_friendly"]
    pixel = next(r for r in rows if r["company"] == "Pixel Co")
    assert pixel["followed"] and not pixel["tracked"]
    hiring = (await client.get("/api/signals", params={"days": 90, "kind": "hiring"})).json()
    assert {r["company"] for r in hiring} == {"Robotics Co", "Worldly"}

    jobs = (await client.get("/api/jobs")).json()["items"]
    assert jobs[0]["signal"]["amount"] == "$20 Mn"
    watch = (await client.get("/api/watches")).json()[0]
    assert watch["signal"]["title"].startswith("Bengaluru-based Pixel Co")

    await client.post("/api/auth/logout")
    public = await client.get("/api/public/signals", params={"days": 90})
    assert public.status_code == 200 and "text" not in json.dumps(public.json())
    assert (await client.get("/api/signals")).status_code == 401


async def test_old_signals_are_purged() -> None:
    async with SessionLocal() as s, fetcher() as f:
        await signals.collect(s, f, NOW)
    async with SessionLocal() as s:
        result = await purge(s, now=NOW + timedelta(days=200))
    assert result["signals"] == 5
