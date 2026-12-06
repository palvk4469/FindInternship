"""Referral leads: a pasted "we're hiring, DM me" post turned into something to act on.

Rules only, no AI, and nothing is invented: a field we can't find stays empty for the student
to fill in. FindIntern never fetches LinkedIn. The draft request comes from the student's
confirmed facts (see `outreach.draft.write_referral`), and the student copies and sends it.
"""

import re
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import urlencode

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Job, ReferralLead, User, UserSettings
from app.services.contacts import emails_in
from app.services.llm import for_user, get_llm
from app.services.outreach import _facts
from app.services.outreach import draft as drafting
from app.sources.normalize import normalize_company, normalize_role

_STUDENT = re.compile(r"\b(intern(ship)?s?|trainee|apprentice|graduate|fresher)\b", re.I)
_URL = re.compile(r"https?://[^\s<>()\"'\]]+", re.I)
_LINKEDIN_POST = re.compile(r"linkedin\.com/(posts/|feed/update/)", re.I)
_LINKEDIN = re.compile(r"(^|\.)linkedin\.com$|(^|\.)lnkd\.in$", re.I)

_NAME_WORD = r"[A-Z][\w&'’\-]*(?:\.\w+)*"  # "Booking.com" yes, "Acme. Role" no
_COMPANY_NAME = rf"{_NAME_WORD}(?:[ \t]+{_NAME_WORD}){{0,3}}"  # never across lines
_COMPANY_PATTERNS = [
    re.compile(rf"(?im:^\s*(?:company|organi[sz]ation)\s*[:\-–]\s*)(?P<c>{_COMPANY_NAME})"),
    re.compile(
        rf"\b(?P<c>{_COMPANY_NAME})\s+(?i:is|are)\s+(?i:actively\s+|now\s+)?"
        r"(?i:hiring|recruiting|looking\s+for)\b"
    ),
    re.compile(rf"\b(?i:team|we|I)\s+(?i:at)\s+(?P<c>{_COMPANY_NAME})"),
    re.compile(rf"\b(?i:hiring)\b[^.\n]{{0,60}}?\b(?i:at)\s+(?P<c>{_COMPANY_NAME})"),
    re.compile(rf"\b(?i:join(?:ing)?|referrals?\s+(?:for|at))\s+(?P<c>{_COMPANY_NAME})"),
    re.compile(r"(?:^|\s)@(?P<c>[A-Z][\w&.\-]+)"),
    re.compile(rf"\bat\s+(?P<c>{_COMPANY_NAME})"),
]
_NOT_A_COMPANY = {
    "we", "i", "my", "our", "the", "team", "linkedin", "hiring", "dm", "referral", "referrals",
    "interns", "intern", "internship", "freshers", "engineers", "developers", "please", "apply",
    "comment", "this", "us", "hr", "if", "folks", "hi", "hello", "everyone", "all", "india",
    "bangalore", "bengaluru", "hyderabad", "pune", "mumbai", "delhi", "remote", "now",
}  # fmt: skip

_ROLE_TAIL = (
    r"(?:intern(?:ship)?s?|engineers?|developers?|analysts?|scientists?|designers?|"
    r"SDE[- ]?(?:I{1,3}|\d)?|associates?|trainees?|managers?)"
)
_ROLE_PATTERNS = [
    re.compile(r"(?:role|position|opening)s?\s*[:\-–]\s*(?P<r>[^\n|•,]{3,80})", re.I),
    re.compile(
        rf"\bhiring\s+(?:for\s+)?(?:an?\s+|multiple\s+|\d+\s+)?(?P<r>[A-Za-z][\w/+&.\- ]{{1,50}}?"
        rf"{_ROLE_TAIL})\b",
        re.I,
    ),
    re.compile(
        r"\b(?P<r>(?:software|backend|back-end|frontend|front-end|full[- ]?stack|data|ml|"
        r"machine learning|ai|devops|cloud|android|ios|mobile|product|qa|test|security|web)"
        r"(?:\s+(?:engineer(?:ing)?|developer|development|analyst|scientist|science|"
        r"design(?:er)?|management))?(?:\s+intern(?:ship)?s?)|SDE[- ]?(?:I{1,3}|\d)?"
        r"(?:\s+intern(?:ship)?s?)?)\b",
        re.I,
    ),
]
_MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
_DEADLINE = re.compile(
    r"\b(?:apply\s+(?:by|before)|deadline|last\s+date(?:\s+to\s+apply)?|closes?\s+on|before)"
    r"\s*(?:is|:|-|on)?\s*(?P<d>\d{1,2}(?:st|nd|rd|th)?\s+"
    + _MONTH
    + r"(?:,?\s+\d{4})?|"
    + _MONTH
    + r"\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?|\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4})",
    re.I,
)
_PERSON_LINE = re.compile(r"^[A-Z][a-z'’\-]+(?:\s+[A-Z][a-z'’.\-]*){1,3}$")
_DEGREE_LINE = re.compile(
    r"^(?:[•·]\s*)?(?:1st|2nd|3rd\+?|Following|Follow|Connect|Verified|Premium)\b|"
    r"^View\b.*\bprofile$|^\d+[hdwmy]\s*[•·]|^[•·]",
    re.I,
)


@dataclass
class ParsedPost:
    company: str = ""
    role: str = ""
    poster_name: str = ""
    poster_headline: str = ""
    post_url: str = ""
    apply_url: str = ""
    contact_email: str = ""
    deadline: str = ""
    links: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _links(text: str) -> list[str]:
    out: list[str] = []
    for m in _URL.finditer(text):
        url = m.group(0).rstrip(".,;:!?)")
        if url not in out:
            out.append(url)
    return out[:20]


def _host(url: str) -> str:
    return re.sub(r"^https?://", "", url, flags=re.I).split("/", 1)[0].split(":", 1)[0].lower()


def _company(text: str, known: set[str]) -> str:
    candidates: list[str] = []
    for pattern in _COMPANY_PATTERNS:
        for m in pattern.finditer(text):
            words = m.group("c").split()
            while words and words[-1].lower().strip(".,") in _NOT_A_COMPANY:
                words.pop()
            while words and words[0].lower() in _NOT_A_COMPANY:
                words.pop(0)
            name = " ".join(words).strip(" .,'’")
            if name and normalize_company(name) and name not in candidates:
                candidates.append(name)
    for name in candidates:  # one we already track jobs from is the safest bet
        if normalize_company(name) in known:
            return name
    return candidates[0] if candidates else ""


def _role(text: str) -> str:
    for pattern in _ROLE_PATTERNS:
        m = pattern.search(text)
        if m:
            role = " ".join(m.group("r").split()).strip(" .,-–")
            if 2 < len(role) <= 80:
                return role[0].upper() + role[1:]
    return ""


def _poster(lines: list[str]) -> tuple[str, str]:
    """A LinkedIn copy starts: name, name again, "• 2nd", headline, "3d •". Only that counts."""
    if not lines or not _PERSON_LINE.match(lines[0]) or len(lines[0]) > 50:
        return "", ""
    name = lines[0]
    rest = [ln for ln in lines[1:6] if ln != name and not _DEGREE_LINE.search(ln)]
    headline = rest[0] if rest and len(rest[0]) <= 200 and re.search(
        r"\bat\b|@|\||engineer|developer|recruit|talent|manager|lead|founder|hr\b", rest[0], re.I
    ) else ""  # fmt: skip
    return name, headline


def parse_post(text: str, known_companies: set[str] | None = None) -> ParsedPost:
    text = text.strip()[:10_000]
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    links = _links(text)
    post_url = next((u for u in links if _LINKEDIN_POST.search(u)), "")
    apply_url = next((u for u in links if not _LINKEDIN.search(_host(u))), "")
    if not apply_url:  # LinkedIn's own job pages and shortlinks are still where to apply
        apply_url = next((u for u in links if "/jobs/view/" in u or "lnkd.in" in u), "")
    name, headline = _poster(lines)
    deadline = _DEADLINE.search(text)
    emails = emails_in(text)
    return ParsedPost(
        company=_company(text, known_companies or set())[:200],
        role=_role(text)[:200],
        poster_name=name[:200],
        poster_headline=headline[:300],
        post_url=post_url[:500],
        apply_url=apply_url[:1000],
        contact_email=emails[0] if emails else "",
        deadline=deadline.group("d")[:60] if deadline else "",
        links=links,
    )


async def known_companies(session: AsyncSession, text: str) -> set[str]:
    """The normalized names, among capitalized phrases in the text, that we track open jobs from."""
    phrases = {
        normalize_company(m.group(0))
        for m in re.finditer(rf"{_COMPANY_NAME}", text[:10_000])
    } - {""}  # fmt: skip
    if not phrases:
        return set()
    rows = await session.scalars(
        select(Job.company_norm).where(Job.company_norm.in_(list(phrases)[:500]),
                                       Job.status == "open").distinct()
    )  # fmt: skip
    return set(rows)


async def link_job(session: AsyncSession, lead: ReferralLead) -> Job | None:
    """The open job this lead is about: the same apply link, else the closest role there."""
    if lead.apply_url:
        job = await session.scalar(
            select(Job).where((Job.apply_url == lead.apply_url) | (Job.url == lead.apply_url))
        )
        if job is not None:
            return job
    if not lead.company_norm:
        return None
    jobs = list(
        await session.scalars(
            select(Job).where(Job.company_norm == lead.company_norm, Job.status == "open",
                              Job.duplicate_of.is_(None)).limit(200)
        )
    )  # fmt: skip
    if not jobs:
        return None
    want = set(normalize_role(lead.role).split()) - {"intern", "interns"}
    if not want:
        return jobs[0] if len(jobs) == 1 else None
    student = bool(_STUDENT.search(lead.role))

    def fit(job: Job) -> int:
        if bool(_STUDENT.search(job.role)) != student:  # an intern post isn't about a manager role
            return 0
        return len(want & set(job.role_norm.split()))

    best = max(jobs, key=fit)
    # One shared word ("engineering") isn't enough when the role names more.
    return best if fit(best) >= min(2, len(want)) else None


def people_search(company: str, role: str) -> list[dict[str, str]]:
    """LinkedIn people searches the student opens themselves. We never fetch them."""
    if not company.strip():
        return []
    base = "https://www.linkedin.com/search/results/people/?"
    area = re.sub(r"\bintern(ship)?s?\b", "", role, flags=re.I).strip() or "engineer"
    return [
        {"label": f"People in {area} at {company}",
         "url": base + urlencode({"keywords": f"{company} {area}"})},
        {"label": f"Recruiters at {company}",
         "url": base + urlencode({"keywords": f"{company} recruiter"})},
        {"label": f"Alumni of your college at {company}",
         "url": base + urlencode({"keywords": company, "network": '["F","S"]'})},
    ]  # fmt: skip


async def draft_request(session: AsyncSession, user: User, lead: ReferralLead) -> None:
    facts, profile = await _facts(session, user.id)
    job = await session.get(Job, lead.job_id) if lead.job_id else None
    settings = await session.get(UserSettings, user.id)
    llm = for_user(get_llm(settings), user.id)
    d = await drafting.write_referral(
        facts, lead.company, lead.role, job, llm, poster_name=lead.poster_name,
        voice_sample=settings.voice_sample if settings else "",
    )  # fmt: skip
    lead.note = d.note
    lead.message = drafting.referral_body(d.message, lead.poster_name, profile)
    lead.evidence, lead.method = d.evidence, d.method
