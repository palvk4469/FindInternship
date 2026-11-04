"""Headless Chromium for reading (and, where allowed, submitting) application forms.

Safety rules:
- only allow-listed ATS hosts are opened, and only if they resolve to public addresses
  (job listings are untrusted input; this stops them from pointing the browser at internal
  services);
- the browser identifies itself normally and uses no stealth tricks;
- bot protection (CAPTCHA, Turnstile...) is detected and never interacted with.
"""

import asyncio
import contextlib
import ipaddress
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from playwright.async_api import Browser, Page, async_playwright
from playwright.async_api import Error as PlaywrightError

from app.config import get_settings
from app.models import Job
from app.netguard import is_private_literal

FORM_HOSTS = ("jobs.lever.co", "job-boards.greenhouse.io", "boards.greenhouse.io",
              "job-boards.eu.greenhouse.io", "jobs.ashbyhq.com")  # fmt: skip
NAV_TIMEOUT_MS = 45_000


class FormUnavailable(Exception):
    """Shown to the student; the application becomes a hand-off."""


def form_url_for(job: Job) -> str:
    """The ATS-hosted application form for a job, or "" if there isn't a supported one."""
    if job.source == "greenhouse" and job.board:
        return f"https://job-boards.greenhouse.io/{job.board}/jobs/{job.external_id}"
    url = job.apply_url or job.url
    host = (urlsplit(url).hostname or "").lower()
    if host == "jobs.lever.co" and not url.rstrip("/").endswith("/apply"):
        return url.rstrip("/") + "/apply"
    if host == "jobs.ashbyhq.com" and not url.rstrip("/").endswith("/application"):
        return url.rstrip("/") + "/application"
    return url if _allowed_host(host) else ""


def _allowed_host(host: str) -> bool:
    extra = get_settings().form_hosts_extra
    return host in FORM_HOSTS or host in extra


async def check_url(url: str) -> None:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    extra = host in get_settings().form_hosts_extra
    if parts.scheme != "https" and not extra:
        raise FormUnavailable("Only secure (https) application forms are supported.")
    if not _allowed_host(host):
        raise FormUnavailable("FindIntern can't read this application site yet.")
    if extra:
        return  # explicitly configured (tests, self-hosted mock boards)
    infos = await asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM)
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise FormUnavailable("The application form address isn't public.")


@asynccontextmanager
async def browser() -> AsyncIterator[Browser]:
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True)
        try:
            yield b
        finally:
            await b.close()


async def open_form(b: Browser, url: str) -> Page:
    await check_url(url)
    context = await b.new_context(locale="en-IN", viewport={"width": 1280, "height": 1800})
    page = await context.new_page()

    async def guard(route):  # type: ignore[no-untyped-def]
        # Sub-resources can go anywhere public, but navigations stay on allowed hosts.
        host = (urlsplit(route.request.url).hostname or "").lower()
        if route.request.is_navigation_request() and route.request.frame == page.main_frame:
            if not _allowed_host(host):
                await route.abort()
                return
        elif is_private_literal(host) and not _allowed_host(host):
            await route.abort()
            return
        await route.continue_()

    await page.route("**/*", guard)
    response = await page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
    if response is not None and response.status in (404, 410):
        raise FormUnavailable("This job's application form is gone; the listing may have closed.")
    if response is not None and response.status >= 400:
        raise FormUnavailable(f"The application site answered with an error ({response.status}).")
    # Busy pages may never go idle; the form is usually there by now anyway.
    with contextlib.suppress(PlaywrightError):
        await page.wait_for_load_state("networkidle", timeout=15_000)
    return page
