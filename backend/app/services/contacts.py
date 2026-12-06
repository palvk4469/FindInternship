"""Hiring contacts that companies published themselves.

Where addresses come from:
- a job listing's own apply email or description (the company put it there for applicants);
- a company's own post in Hacker News' "Who is hiring?" thread (posted to be contacted);
- a student, for their own outreach (private to them).

What FindIntern never does: guess addresses from name patterns, "verify" them by probing mail
servers, read LinkedIn, or keep an address its owner asked to remove (`ContactOptOut`).
"""

import hashlib
import re
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CompanyContact, CompanySignal, ContactOptOut, Job
from app.sources.normalize import normalize_company
from app.sources.scam import FREE_MAIL

EMAIL = re.compile(
    r"\b[a-z0-9][a-z0-9._%+-]{0,63}@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,24}\b", re.I
)
_AT = re.compile(r"\s*[\[(]\s*at\s*[\])]\s*", re.I)
_DOT = re.compile(r"\s*[\[(]\s*dot\s*[\])]\s*", re.I)
_ROLE = re.compile(r"^(careers?|jobs?|hr|hiring|talent|recruit\w*|people|internships?|interns?|"
                   r"work|join|apply|team|founders?|hello|contact)([._+-]|$)", re.I)  # fmt: skip
_NOT_FOR_HIRING = re.compile(r"^(no-?reply|do-?not-?reply|support|help|sales|billing|press|media|"
                             r"legal|privacy|abuse|security|unsubscribe|info)\b", re.I)  # fmt: skip
_PLACEHOLDER_DOMAINS = ("example.com", "example.org", "example.net", "domain.com", "email.com")
MAX_PER_SOURCE = 3
KEEP_FOR = timedelta(days=365)  # public contacts not seen again for a year are deleted
HN_WINDOW = timedelta(days=45)


def email_hash(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


def is_free_mail(email: str) -> bool:
    domain = email.rsplit("@", 1)[-1]
    return any(domain == d or domain.startswith(d) for d in FREE_MAIL)


def kind_of(email: str) -> str:
    return "role" if _ROLE.match(email.split("@", 1)[0]) else "person"


def emails_in(text: str) -> list[str]:
    """Hiring addresses in text, including "jobs [at] acme [dot] com". Lowercase, in order."""
    text = _DOT.sub(".", _AT.sub("@", text or ""))
    found: list[str] = []
    for match in EMAIL.finditer(text):
        email = match.group(0).lower().rstrip(".")
        local, domain = email.split("@", 1)
        if _NOT_FOR_HIRING.match(local) or domain.endswith(_PLACEHOLDER_DOMAINS):
            continue
        if email not in found:
            found.append(email)
    return found[:MAX_PER_SOURCE]


@dataclass
class Found:
    company: str
    email: str
    source: str
    source_url: str


async def _opted_out(session: AsyncSession, emails: Iterable[str]) -> set[str]:
    hashes = {email_hash(e): e for e in emails}
    if not hashes:
        return set()
    rows = await session.scalars(
        select(ContactOptOut.email_hash).where(ContactOptOut.email_hash.in_(hashes))
    )
    return {hashes[h] for h in rows}


async def _published(session: AsyncSession, now: datetime) -> list[Found]:
    found: list[Found] = []
    jobs = await session.execute(
        select(Job.company, Job.url, Job.apply_url, Job.description).where(
            Job.status == "open",
            Job.duplicate_of.is_(None),
            or_(Job.apply_url.ilike("mailto:%"), Job.description.contains("@"),
                Job.description.ilike("%[at]%"), Job.description.ilike("%(at)%")),
        )
    )  # fmt: skip
    for company, url, apply_url, description in jobs:
        apply = (
            apply_url.removeprefix("mailto:").split("?")[0]
            if apply_url.startswith("mailto:")
            else ""
        )
        for email in emails_in(f"{apply}\n{description}"):
            found.append(Found(company, email, "job", url))
    posts = await session.execute(
        select(CompanySignal.company, CompanySignal.url, CompanySignal.details).where(
            CompanySignal.source == "hn", CompanySignal.published_at > now - HN_WINDOW
        )
    )
    for company, url, details in posts:
        for email in emails_in((details or {}).get("text", "")):
            found.append(Found(company, email, "hn", url))
    return found


async def collect(session: AsyncSession, now: datetime) -> int:
    """Store addresses published in open jobs and recent HN hiring posts. Returns how many new."""
    found = await _published(session, now)
    blocked = await _opted_out(session, (f.email for f in found))
    existing = {
        (row.company_norm, row.email): row
        for row in await session.scalars(
            select(CompanyContact).where(CompanyContact.owner_id.is_(None))
        )
    }
    new = 0
    for f in found:
        norm = normalize_company(f.company)
        if not norm or f.email in blocked:
            continue
        row = existing.get((norm, f.email))
        if row is not None:
            row.last_seen_at = now
            continue
        row = CompanyContact(
            company=f.company[:200], company_norm=norm, email=f.email, kind=kind_of(f.email),
            source=f.source, source_url=f.source_url[:1000], free_mail=is_free_mail(f.email),
            found_at=now, last_seen_at=now,
        )  # fmt: skip
        session.add(row)
        existing[(norm, f.email)] = row
        new += 1
    await session.execute(
        delete(CompanyContact).where(
            CompanyContact.owner_id.is_(None), CompanyContact.last_seen_at < now - KEEP_FOR
        )
    )
    await session.commit()
    return new


async def visible(
    session: AsyncSession, company_norm: str, user_id: uuid.UUID
) -> list[CompanyContact]:
    """A company's published contacts, plus the ones this student added. Role addresses first."""
    rows = list(
        await session.scalars(
            select(CompanyContact)
            .where(
                CompanyContact.company_norm == company_norm,
                or_(CompanyContact.owner_id.is_(None), CompanyContact.owner_id == user_id),
            )
            .order_by(CompanyContact.found_at.desc())
        )
    )
    blocked = await _opted_out(session, {r.email for r in rows})
    rows = [r for r in rows if r.email not in blocked]
    return sorted(rows, key=lambda r: (r.owner_id is None, r.kind != "role", r.free_mail))


async def counts(session: AsyncSession, company_norms: list[str]) -> dict[str, int]:
    if not company_norms:
        return {}
    rows = await session.execute(
        select(CompanyContact.company_norm, func.count())
        .where(CompanyContact.company_norm.in_(company_norms), CompanyContact.owner_id.is_(None))
        .group_by(CompanyContact.company_norm)
    )
    return {norm: n for norm, n in rows}


async def add_own(
    session: AsyncSession, user_id: uuid.UUID, company: str, email: str, name: str, title: str
) -> CompanyContact | None:
    """A contact the student found themselves. None if its owner opted out."""
    email = email.strip().lower()
    if await _opted_out(session, [email]):
        return None
    norm = normalize_company(company)
    row = await session.scalar(
        select(CompanyContact).where(CompanyContact.owner_id == user_id,
                                     CompanyContact.company_norm == norm,
                                     CompanyContact.email == email)
    )  # fmt: skip
    if row is None:
        row = CompanyContact(company=company[:200], company_norm=norm, email=email,
                             kind=kind_of(email), source="student", owner_id=user_id,
                             free_mail=is_free_mail(email))  # fmt: skip
        session.add(row)
    row.name, row.title = name[:200], title[:200]
    await session.commit()
    return row


async def opt_out(session: AsyncSession, email: str) -> int:
    """Remove an address everywhere and keep it out. Returns how many rows were deleted."""
    email = email.strip().lower()
    digest = email_hash(email)
    if await session.get(ContactOptOut, digest) is None:
        session.add(ContactOptOut(email_hash=digest))
    result = await session.execute(delete(CompanyContact).where(CompanyContact.email == email))
    await session.commit()
    return int(getattr(result, "rowcount", 0) or 0)
