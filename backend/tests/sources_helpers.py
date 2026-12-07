"""Serve saved fixtures in place of the real job sites."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from app.sources.fetch import HttpFetcher

FIXTURES = Path(__file__).parent / "fixtures"
INTERNSHALA_ROBOTS = """User-Agent: *
Disallow: /*?*
Disallow: /internship/details/
Disallow: /student
User-agent: GPTBot
Disallow: /
"""


def fixture(path: str) -> str:
    return (FIXTURES / path).read_text()


Route = Callable[[httpx.Request], httpx.Response | None]


def default_routes(overrides: dict[str, Any] | None = None) -> Route:
    """Map URLs to fixture responses. `overrides` maps a URL substring to a status code,
    a dict/list (JSON body) or a str (HTML body)."""
    overrides = overrides or {}

    def route(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        for needle, value in overrides.items():
            if needle in url:
                if isinstance(value, int):
                    return httpx.Response(value, text="")
                if isinstance(value, str):
                    return httpx.Response(200, text=value)
                return httpx.Response(200, json=value)
        if url.endswith("/robots.txt"):
            if "internshala" in url:
                return httpx.Response(200, text=INTERNSHALA_ROBOTS)
            return httpx.Response(200, text="User-Agent: *\nAllow: /\nDisallow: /global/\n")
        if "boards-api.greenhouse.io" in url:
            return httpx.Response(200, json=json.loads(fixture("greenhouse/board.json")))
        if "api.lever.co" in url:
            return httpx.Response(200, json=json.loads(fixture("lever/postings.json")))
        if "api.ashbyhq.com" in url:
            return httpx.Response(200, json=json.loads(fixture("ashby/board.json")))
        if "api.smartrecruiters.com" in url:
            if "/postings?" in url:
                return httpx.Response(
                    200, json=json.loads(fixture("smartrecruiters/postings.json"))
                )
            if url.endswith("/postings/744000000000001"):
                return httpx.Response(200, json=json.loads(fixture("smartrecruiters/detail.json")))
            return httpx.Response(404, text="")
        if ".recruitee.com/api/offers" in url:
            return httpx.Response(200, json=json.loads(fixture("recruitee/offers.json")))
        if "apply.workable.com/api/v1/widget/accounts/examplelabs" in url:
            return httpx.Response(200, json=json.loads(fixture("workable/board.json")))
        if url.startswith("https://examplebreezy.breezy.hr/json"):
            return httpx.Response(200, json=json.loads(fixture("breezy/jobs.json")))
        if url.startswith("https://examplebreezy.breezy.hr/p/a1b2c3d4e5f6"):
            return httpx.Response(200, text=fixture("breezy/page.html"))
        if url.rstrip("/").endswith("carrerlift.in/jobs"):
            return httpx.Response(200, text=fixture("careerlift/jobs.html"))
        if "carrerlift.in/jobs/acadza-ai-intern-remote-ad7306a3" in url:
            return httpx.Response(
                200, text=fixture("careerlift/acadza-ai-intern-remote-ad7306a3.html")
            )
        if "carrerlift.in/jobs/" in url:
            return httpx.Response(404, text="")
        if "internshala.com" in url:
            return httpx.Response(200, text=fixture("internshala/listing.html"))
        return httpx.Response(404, text="")

    return route


def make_fetcher(route: Route | None = None, log: list[str] | None = None) -> HttpFetcher:
    route = route or default_routes()

    def handler(request: httpx.Request) -> httpx.Response:
        if log is not None:
            log.append(str(request.url))
        response = route(request)
        assert response is not None
        return response

    return HttpFetcher(min_interval=0, max_retries=0, transport=httpx.MockTransport(handler))
