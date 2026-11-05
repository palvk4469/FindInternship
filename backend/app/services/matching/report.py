"""Resume versus a job description: which of the listing's technologies your resume shows.

Works on pasted text with no AI, so anyone can use it without an account. It only ever tells
you to add something you have really done. Padding a resume with skills you lack gets you
interviews you can't pass, and FindIntern won't suggest it.
"""

import re
from dataclasses import dataclass, field

from app.services.resume.extract import KNOWN_SKILLS, mentions_term
from app.services.resume.sections import split_sections

MAX_CHARS = 12_000

_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_PHONE = re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{8,15}\d)(?!\d)")
_BULLET = re.compile(r"^\s*[•●○◦▪■\-–*]\s+")


@dataclass
class Report:
    job_terms: list[str]
    matched: list[str]
    missing: list[str]
    coverage: int | None  # percent of the listing's technologies the resume shows
    resume_notes: list[str] = field(default_factory=list)
    advice: list[str] = field(default_factory=list)


def _terms(text: str) -> list[str]:
    return [s for s in KNOWN_SKILLS if mentions_term(s, text)]


def resume_notes(resume: str) -> list[str]:
    """Things that make a resume harder for people and scanning software to read."""
    notes = []
    if not _EMAIL.search(resume) and not _PHONE.search(resume):
        notes.append("I can't find an email or phone number. Put both at the top.")
    _, sections = split_sections(resume)
    missing = [
        label
        for key, label in (("education", "Education"), ("skills", "Skills"))
        if key not in sections
    ]
    if "experience" not in sections and "projects" not in sections:
        missing.append("Projects or Experience")
    if missing:
        notes.append(
            "I can't find a heading for: " + ", ".join(missing) + ". Plain headings like these "
            "help scanners and readers find things."
        )
    bullets = [ln for ln in resume.splitlines() if _BULLET.match(ln)]
    if len(bullets) >= 4 and sum(bool(re.search(r"\d", b)) for b in bullets) / len(bullets) < 0.2:
        notes.append(
            "Few of your bullet points contain a number. Add real figures where you have them: "
            "users, speed, size, hours saved."
        )
    if len(resume.strip()) < 400:
        notes.append("This is very short. If it's your full resume, add your projects and skills.")
    return notes


def build_report(job: str, resume: str) -> Report:
    wanted = _terms(job)
    matched = [t for t in wanted if mentions_term(t, resume)]
    missing = [t for t in wanted if t not in matched]
    coverage = round(100 * len(matched) / len(wanted)) if wanted else None
    advice = []
    if missing:
        advice.append(
            "If you have really used " + ", ".join(missing[:6]) + ", show it where you used it, "
            "in a project or job line. If you haven't, don't add it: you'd be asked about it."
        )
    if matched:
        advice.append(
            "Put " + ", ".join(matched[:4]) + " near the top of your skills and in your bullet "
            "points for this role."
        )
    if not wanted:
        advice.append(
            "I couldn't recognise specific technologies in this listing, so there's nothing to "
            "compare. Read it for what it asks, and use its own words where they're true."
        )
    return Report(wanted, matched, missing, coverage, resume_notes(resume), advice)
