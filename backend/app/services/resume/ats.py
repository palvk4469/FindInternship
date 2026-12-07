"""How an applicant tracking system (ATS) is likely to read a tailored resume, and how to help it.

Two parts, both without AI:

- `add_matching_skills`: technologies the job asks for that the student really has (in their
  confirmed skills or project tech) but the tailored resume leaves out are added to its skills.
  Nothing outside the student's facts is ever added.
- `ats_report`: reads the generated PDF's text the way a parser does and scores it: keyword match
  with the listing, the job title's words, and format checks (contact details, standard
  headings, one page, figures in bullets). Missing keywords the student doesn't have are listed
  as things to learn, never to add.
"""

import asyncio
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from app.models import Job
from app.schemas.profile import ProfileFacts
from app.schemas.tailoring import TailoredContent
from app.services.matching.keywords import _role_core
from app.services.resume.extract import KNOWN_SKILLS, mentions_term

KEYWORD_WEIGHT, TITLE_WEIGHT, FORMAT_WEIGHT = 65, 15, 20
# Listings often name 20+ technologies; covering a dozen of them is a full match.
KEYWORD_CAP = 12
_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_PHONE = re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{8,15}\d)(?!\d)")
_BULLET = re.compile(r"^\s*[•●▪\-–*]\s*")
_DISPLAY = {s.lower(): s for s in KNOWN_SKILLS}


@dataclass
class AtsCheck:
    label: str
    ok: bool
    tip: str = ""


@dataclass
class AtsReport:
    score: int  # 0-100
    keyword_score: int | None  # None when the listing names no technologies we recognise
    title_score: int
    matched: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)  # asked for, not in the student's facts
    added: list[str] = field(default_factory=list)  # from the facts, added by FindIntern
    checks: list[AtsCheck] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _variants(term: str) -> list[str]:
    """ "React.js" also counts as "React" and "ReactJS"; "Node.js" as "Node"."""
    base = re.sub(r"(?i)\.?js$", "", term).strip()
    out = [term]
    if base and base.lower() != term.lower():
        out += [base, f"{base}JS", f"{base}.js"]
    return out


def mentions(term: str, text: str) -> bool:
    return any(mentions_term(v, text) for v in _variants(term))


def wanted_terms(job: Job) -> list[str]:
    """The technologies a listing asks for, in display form, without duplicates."""
    text = f"{job.role}\n{' '.join(job.skills)}\n{job.description}"
    terms = [s for s in KNOWN_SKILLS if mentions_term(s, text)]
    terms += [s.strip() for s in job.skills if s and 1 < len(s.strip()) <= 40]
    seen: set[str] = set()
    out = []
    for t in terms:
        key = re.sub(r"(?i)\.?js$", "", t).lower()
        if key not in seen:
            seen.add(key)
            out.append(_DISPLAY.get(t.lower(), t))
    return out


def _fact_terms(facts: ProfileFacts) -> list[str]:
    terms = [*facts.skills, *(t for p in facts.projects for t in p.tech)]
    return list(dict.fromkeys(t.strip() for t in terms if t and t.strip()))


def add_matching_skills(content: TailoredContent, facts: ProfileFacts, job: Job) -> list[str]:
    """Put the student's own skills that the job asks for into the resume. Returns those added."""
    wanted = wanted_terms(job)
    listed = " | ".join(content.skills)
    added = []
    for term in _fact_terms(facts):
        asked = any(mentions(w, term) or mentions(term, w) for w in wanted)
        if asked and not mentions(term, listed):
            added.append(term)
            listed += f" | {term}"
    if added:
        # First in the list: they are what this job asks for.
        content.skills = [*added, *content.skills]
    return added


def _headings_found(text: str) -> list[str]:
    lines = {ln.strip().lower() for ln in text.splitlines()}
    return [h for h in ("education", "skills", "experience", "projects")
            if any(ln == h or ln.endswith(f" {h}") for ln in lines)]  # fmt: skip


def ats_report(
    text: str, page_count: int, job: Job, facts: ProfileFacts, added: list[str] | None = None
) -> AtsReport:
    """Score the resume text as extracted from its PDF."""
    wanted = wanted_terms(job)
    matched = [t for t in wanted if mentions(t, text)]
    have = " | ".join(_fact_terms(facts))
    missing = [t for t in wanted if t not in matched and not mentions(t, have)]
    keyword_score = (
        min(100, round(100 * len(matched) / min(len(wanted), KEYWORD_CAP))) if wanted else None
    )

    core = [w for w in _role_core(job.role) if len(w) > 2]
    words = set(_role_core(text))  # "Developer", "Development" count as "engineer", as in matching
    title_hits = sum(1 for w in core if w in words)
    title_score = round(100 * title_hits / len(core)) if core else 100

    lines = [ln for ln in text.splitlines() if ln.strip()]
    bullets = [ln for ln in lines if _BULLET.match(ln)]
    with_figures = sum(bool(re.search(r"\d", b)) for b in bullets)
    headings = _headings_found(text)
    figures_ok = not bullets or with_figures / len(bullets) >= 0.3
    checks = [
        AtsCheck("Email and phone number are readable", bool(_EMAIL.search(text))
                 and bool(_PHONE.search(text)),
                 "Add a phone number on Profile, so recruiters can call you."),
        AtsCheck("Your name is on its own first line",
                 bool(lines) and not _EMAIL.search(lines[0]) and not _PHONE.search(lines[0])),
        AtsCheck("Standard section headings", {"education", "skills"} <= set(headings)
                 and bool({"experience", "projects"} & set(headings)),
                 "Add your education, skills and at least one project or job on Profile."),
        AtsCheck("Fits on one page", page_count == 1,
                 "Remove older or less relevant projects on Profile to keep it to one page."),
        AtsCheck("Bullets show results with numbers", figures_ok,
                 "Add real figures to your bullets on Profile: users, speed, size, time saved."),
    ]  # fmt: skip
    format_score = round(100 * sum(c.ok for c in checks) / len(checks))

    if keyword_score is None:
        weights = TITLE_WEIGHT + FORMAT_WEIGHT
        score = (TITLE_WEIGHT * title_score + FORMAT_WEIGHT * format_score) / weights
    else:
        score = (
            KEYWORD_WEIGHT * keyword_score + TITLE_WEIGHT * title_score
            + FORMAT_WEIGHT * format_score
        ) / 100  # fmt: skip
    return AtsReport(
        score=round(score), keyword_score=keyword_score, title_score=title_score,
        matched=matched, missing=missing, added=list(added or []), checks=checks,
    )  # fmt: skip


async def check_pdf(pdf: bytes, job: Job, facts: ProfileFacts, added: list[str]) -> AtsReport:
    """`ats_report` on the text a parser gets out of the generated PDF."""
    from app.services.resume.pdf import read_pdf

    parsed = await asyncio.to_thread(read_pdf, pdf)
    return ats_report(parsed.text, parsed.page_count, job, facts, added)
