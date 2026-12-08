"""What a student is looking for, read the same way by every job list and by saved searches.

"Looking for" kinds widen the plain job types: `fresher` is a full-time job a new graduate can
get (one whose title or experience ask says entry level), `early` is internships and fresher jobs
together. The search box also understands plain words, so "remote fresher react" means remote
fresher jobs mentioning React.
"""

import re
from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy import ColumnElement, and_, or_

from app.models import Job

JobKind = Literal["", "early", "internship", "fresher", "full_time", "part_time", "contract"]
# Only listings that say so (a new-grad, junior or associate title, or at most a year asked for).
# Unstated levels were mostly experienced roles when checked on 2026-12-08, so they stay under
# "All full-time" instead.
FRESHER_LEVELS = ("entry",)
MAX_TERMS = 6

# Phrases first, so "full time" isn't read as two search words.
_KIND_WORDS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"\b(new[\s-]?grads?|entry[\s-]?level|full[\s-]?time|freshers?|fresher jobs?)\b", re.I
        ),
        "fresher",
    ),  # fmt: skip
    (re.compile(r"\b(internships?|interns?)\b", re.I), "internship"),
]
_REMOTE_WORDS = re.compile(r"\b(remote|wfh|work[\s-]from[\s-]home)\b", re.I)


@dataclass
class Query:
    terms: list[str] = field(default_factory=list)
    kind: str = ""
    workplace: str = ""


def read_query(q: str, kind: str = "", workplace: str = "") -> Query:
    """Split the search box into text terms and the filters its words name. A word the student
    typed beats the filter left at its default."""
    text = q
    named = set()
    for pattern, word_kind in _KIND_WORDS:
        if pattern.search(text):
            text = pattern.sub(" ", text)
            named.add(word_kind)
    if named:
        # "intern or fresher" asks for both.
        kind = named.pop() if len(named) == 1 else "early"
    if _REMOTE_WORDS.search(text):
        text = _REMOTE_WORDS.sub(" ", text)
        workplace = "remote"
    return Query([t.lower() for t in text.split()[:MAX_TERMS]], kind, workplace)


def kind_clause(kind: str) -> ColumnElement[bool] | None:
    internship = Job.job_type == "internship"
    fresher = and_(Job.job_type == "full_time", Job.level.in_(FRESHER_LEVELS))
    if kind == "early":
        return or_(internship, fresher)
    if kind == "fresher":
        return fresher
    return Job.job_type == kind if kind else None


def kind_matches(job: Job, kind: str) -> bool:
    """`kind_clause` for one job in memory (saved-search alerts)."""
    fresher = job.job_type == "full_time" and (job.level or "") in FRESHER_LEVELS
    if kind == "early":
        return job.job_type == "internship" or fresher
    if kind == "fresher":
        return fresher
    return not kind or job.job_type == kind
