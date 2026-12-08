"""Fast, explainable scoring without an LLM. Also picks which jobs are worth an LLM call."""

import uuid
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from app.models import Job, Resume
from app.schemas.preferences import PreferencesData
from app.schemas.profile import ProfileFacts
from app.services.resume.extract import KNOWN_SKILLS, mentions_term
from app.sources.normalize import normalize_role

# Level words say nothing about the *field*; job type is filtered separately.
_LEVEL_WORDS = {"intern", "interns", "trainee", "fresher", "freshers", "junior", "jr",
                "associate", "graduate", "entry", "level", "apprentice", "senior", "sr",
                "lead", "staff", "principal", "mid", "ii", "iii"}  # fmt: skip
_ACRONYMS = {
    "sde": "software development engineer",
    "swe": "software engineer",
    "sdet": "software development engineer test",
    "ml": "machine learning",
    "ai": "artificial intelligence",
    "ds": "data science",
    "qa": "quality assurance",
    "ui": "user interface",
    "ux": "user experience",
    "fe": "frontend",
    "be": "backend",
    "devops": "devops",
}
# Titles use these interchangeably: "Software Engineering Intern" is "Software Developer Intern".
_SAME_WORD = {
    "engineering": "engineer", "engineers": "engineer", "developer": "engineer",
    "developers": "engineer", "development": "engineer", "programmer": "engineer",
    "analytics": "analyst", "analysts": "analyst", "scientists": "scientist",
}  # fmt: skip
COVERAGE_CAP = 6  # covering 6 of a listing's technologies counts as full coverage


def _role_core(role: str) -> list[str]:
    words: list[str] = []
    for w in normalize_role(role).split():
        words += [_SAME_WORD.get(x, x) for x in _ACRONYMS.get(w, w).split()]
    return [w for w in words if w not in _LEVEL_WORDS and w not in ("in", "of")]


def role_similarity(wanted: str, title: str) -> int:
    """Share of the wanted role's words found in the job title (typos tolerated).
    "Backend" vs "Backend Developer" → 100; "Data Analyst" vs "Data Scientist" → 50.
    Character-level fuzzy matching is avoided: it rates "backend" ~ "marketing"."""
    want, have = _role_core(wanted), set(_role_core(title))
    if not want or not have:
        return 0
    hits = sum(1 for w in want if w in have or any(fuzz.ratio(w, h) >= 88 for h in have))
    return round(100 * hits / len(want))


def candidate_terms(facts: ProfileFacts, prefs: PreferencesData) -> dict[str, str]:
    """lowercase term -> display form, from the student's skills, project tech and keywords."""
    terms: dict[str, str] = {}
    for t in [*facts.skills, *(x for p in facts.projects for x in p.tech), *prefs.keywords]:
        t = t.strip()
        if 0 < len(t) <= 40:
            terms.setdefault(t.lower(), t)
    return terms


def _job_text(job: Job) -> str:
    return f"{job.role}\n{' '.join(job.skills)}\n{job.description}"


def job_terms(job: Job) -> set[str]:
    """Technologies the listing mentions (lowercase)."""
    text = _job_text(job)
    found = {s.lower() for s in KNOWN_SKILLS if mentions_term(s, text)}
    return found | {s.lower() for s in job.skills if s}


@dataclass
class KeywordResult:
    score: int
    matched: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    role_similarity: int = 0
    resume_id: uuid.UUID | None = None


def best_resume(resumes: list[Resume], wanted: set[str], role: str) -> uuid.UUID | None:
    best, best_score = None, -1.0
    role_words = set(_role_core(role))
    for r in resumes:
        overlap = sum(1 for t in wanted if mentions_term(t, r.text))
        tag_bonus = 2 * len(role_words & {w for t in r.tags for w in _role_core(t)})
        label_bonus = 2 * len(role_words & set(_role_core(r.label)))
        score = overlap + tag_bonus + label_bonus
        if score > best_score:
            best, best_score = r.id, score
    return best


def keyword_score(
    job: Job, facts: ProfileFacts, prefs: PreferencesData, resumes: list[Resume]
) -> KeywordResult:
    terms = candidate_terms(facts, prefs)
    text = _job_text(job)
    matched = [display for display in terms.values() if mentions_term(display, text)]
    wanted = job_terms(job)
    covered = {m.lower() for m in matched} & wanted
    missing = sorted(wanted - set(terms))[:8]
    # A listing that names no technologies can't be judged on skills: count it as neutral.
    coverage = min(1.0, len(covered) / min(len(wanted), COVERAGE_CAP)) if wanted else 0.5
    role_sim = max(role_similarity(r, job.role) for r in prefs.roles) if prefs.roles else 50
    breadth = min(len(matched), 5) / 5
    score = 0.5 * role_sim + 40 * coverage + 10 * breadth
    return KeywordResult(
        score=max(0, min(100, round(score))),
        matched=matched[:12],
        missing=missing,
        role_similarity=role_sim,
        resume_id=best_resume(resumes, wanted, job.role),
    )
