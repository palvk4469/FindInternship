"""Stops user- or scraper-supplied addresses from reaching internal services (SSRF)."""

import asyncio
import ipaddress
import socket

from app.config import get_settings

SMTP_PORTS = {25, 465, 587, 2525}


class TargetRefused(Exception):
    """Shown to the student."""


def _is_public(ip: str) -> bool:
    return ipaddress.ip_address(ip.split("%")[0]).is_global


def is_private_literal(host: str) -> bool:
    """True for localhost and IP literals that aren't public. Doesn't touch the network."""
    host = host.strip("[]").lower().rstrip(".")
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        return True
    try:
        return not _is_public(host)
    except ValueError:
        return False  # a hostname


async def resolves_public(host: str) -> bool:
    """True only if the host resolves, and every address it resolves to is public."""
    if is_private_literal(host):
        return False
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError:
        return False
    return bool(infos) and all(_is_public(str(info[4][0])) for info in infos)


def private_smtp_allowed() -> bool:
    settings = get_settings()
    if settings.allow_private_smtp is not None:
        return settings.allow_private_smtp
    return settings.env != "prod"


async def check_personal_smtp(host: str, port: int, *, tls: bool) -> None:
    """A student's mail settings must not be a way to probe the server's network, and must
    not send their password in the clear. Self-hosters with a private mail server can set
    ALLOW_PRIVATE_SMTP=true."""
    if private_smtp_allowed():
        return
    if port not in SMTP_PORTS:
        raise TargetRefused("Use a standard mail port: 587, 465, 2525 or 25.")
    if not tls:
        raise TargetRefused("Turn on STARTTLS or use port 465, so your password stays encrypted.")
    if not await resolves_public(host):
        raise TargetRefused(f"Couldn't find a public mail server called {host}.")
