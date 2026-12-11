"""Polite HTTP access to job sites.

- identifies itself honestly (no fake browser User-Agent),
- obeys robots.txt for HTML pages,
- spaces out requests per host and backs off on 429/5xx,
- treats 403s and bot challenges as a hard stop (`BlockedError`), never something to evade.
"""

import asyncio
import random
import time
from typing import Any
from urllib.parse import urlsplit

import httpx

from app import __version__
from app.netguard import is_private_literal
from app.sources.robots import RobotsPolicy

USER_AGENT = f"FindInternBot/{__version__} (+https://github.com/findintern/findintern)"
_CHALLENGE_MARKERS = (
    "cf-challenge",
    "challenge-platform",
    "Attention Required! | Cloudflare",
    "Vercel Security Checkpoint",
    "g-recaptcha-response",  # a CAPTCHA form standing in for the page
)


class SourceError(Exception):
    """A source failed in a way worth retrying later."""


class UnreachableError(SourceError):
    """The host didn't answer at all, even after retries (down, or not reachable from here)."""


class BlockedError(SourceError):
    """The site refused us (403, bot challenge, robots.txt). Don't retry soon."""


async def _refuse_private(request: httpx.Request) -> None:
    """A site must not be able to redirect the harvester into the server's own network."""
    if is_private_literal(request.url.host):
        raise BlockedError(f"Refused to fetch a private address: {request.url.host}")


class HttpFetcher:
    def __init__(
        self,
        *,
        min_interval: float = 1.0,
        timeout: float = 30.0,
        max_retries: int = 3,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.min_interval = min_interval
        self.max_retries = max_retries
        # httpx's timeout applies to each connect or read, so a server that stalls in between
        # can hold a request open for good (one held a whole harvest for 30 minutes). This caps
        # the whole request.
        self.deadline = timeout * 2
        self._client = httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en-IN,en;q=0.9"},
            timeout=timeout,
            follow_redirects=True,
            event_hooks={"request": [_refuse_private]},
            transport=transport,
        )
        self._last_request: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._robots: dict[str, RobotsPolicy] = {}

    async def __aenter__(self) -> "HttpFetcher":
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._client.aclose()

    async def _wait_turn(self, host: str) -> None:
        lock = self._locks.setdefault(host, asyncio.Lock())
        async with lock:
            elapsed = time.monotonic() - self._last_request.get(host, 0.0)
            delay = self.min_interval - elapsed
            if delay > 0:
                await asyncio.sleep(delay + random.uniform(0, self.min_interval * 0.3))  # noqa: S311
            self._last_request[host] = time.monotonic()

    async def _robots_for(self, url: str) -> RobotsPolicy:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            try:
                resp = await self._request("GET", f"{origin}/robots.txt", check_robots=False)
                text = resp.text if resp.status_code == 200 else ""
            except SourceError:
                text = ""
            self._robots[origin] = RobotsPolicy(text)
        return self._robots[origin]

    async def _request(
        self, method: str, url: str, *, check_robots: bool, json: Any = None
    ) -> httpx.Response:
        if check_robots:
            parts = urlsplit(url)
            path = parts.path + (f"?{parts.query}" if parts.query else "")
            if not (await self._robots_for(url)).allowed(USER_AGENT, path or "/"):
                raise BlockedError(f"robots.txt disallows {path}")
        host = urlsplit(url).netloc
        for attempt in range(self.max_retries + 1):
            await self._wait_turn(host)
            try:
                async with asyncio.timeout(self.deadline):
                    resp = await self._client.request(method, url, json=json)
            except (httpx.TransportError, TimeoutError) as exc:
                if attempt == self.max_retries:
                    reason = str(exc) or f"no answer in {self.deadline:g}s"
                    raise UnreachableError(f"Network error for {host}: {reason}") from exc
                await asyncio.sleep(2**attempt)
                continue
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                retry_after = resp.headers.get("retry-after", "")
                wait = float(retry_after) if retry_after.isdigit() else 2 ** (attempt + 1)
                await asyncio.sleep(min(wait, 60))
                continue
            return resp
        raise SourceError(f"{host} kept failing")  # pragma: no cover

    async def get(self, url: str, *, html: bool = False) -> httpx.Response:
        """GET a URL. `html=True` applies robots.txt and bot-challenge detection."""
        resp = await self._request("GET", url, check_robots=html)
        if resp.status_code == 403 or (
            html and any(marker in resp.text[:20_000] for marker in _CHALLENGE_MARKERS)
        ):
            raise BlockedError(f"{urlsplit(url).netloc} blocked the request ({resp.status_code})")
        return resp

    async def get_json(self, url: str) -> Any:
        resp = await self.get(url)
        if resp.status_code == 404:
            raise SourceError(f"Not found: {url}")
        if resp.status_code >= 400:
            raise SourceError(f"{resp.status_code} from {url}")
        try:
            return resp.json()
        except ValueError as exc:
            raise SourceError(f"Invalid JSON from {url}") from exc

    async def post_json(self, url: str, payload: Any, *, check_robots: bool = True) -> Any:
        """POST a JSON query. robots.txt applies unless the caller has a documented reason."""
        resp = await self._request("POST", url, check_robots=check_robots, json=payload)
        if resp.status_code == 403:
            raise BlockedError(f"{urlsplit(url).netloc} blocked the request (403)")
        if resp.status_code >= 400:
            raise SourceError(f"{resp.status_code} from {url}")
        try:
            return resp.json()
        except ValueError as exc:
            raise SourceError(f"Invalid JSON from {url}") from exc

    async def get_html(self, url: str) -> str:
        resp = await self.get(url, html=True)
        if resp.status_code >= 400:
            raise SourceError(f"{resp.status_code} from {url}")
        return resp.text
