"""What someone is looking for, read the same way by every job list and by saved searches.

"Looking for" kinds widen the plain job types: `fresher` is a full-time job a new graduate can
get (one whose title or experience ask says entry level), `early` is internships and fresher jobs
together, and `experienced` is every other full-time job. The search box also understands plain
words, so "remote fresher react" means remote fresher jobs mentioning React.
"""

import re
from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy import ColumnElement, and_, case, func, literal_column, or_, select
from sqlalchemy.orm import InstrumentedAttribute, aliased

from app.models import Job
from app.services.places import escape_like, place_clause

JobKind = Literal[
    "", "early", "internship", "fresher", "experienced", "full_time", "part_time", "contract"
]
# Only listings that say so (a new-grad, junior or associate title, or at most a year asked for).
# Unstated levels were mostly experienced roles when checked on 2026-12-08, so they stay under
# "All full-time" instead.
FRESHER_LEVELS = ("entry",)
# Full-time roles that aren't for freshers, including those that don't say (mostly experienced).
NOT_EXPERIENCED_LEVELS = ("intern", "entry")
MAX_TERMS = 6
# Descriptions are searched through a word index (`ix_jobs_description_search`), not by reading
# every one: on a small server that read took 6-8 s a search. The expression here must stay the
# same as the index's, or Postgres can't use it.
SEARCH_DOC_CHARS = 10_000
_WORD = re.compile(r"[a-z0-9]{2,}")
# Skill names made of symbols, spelled as words in the document and in searches, so the index
# can find them. The space in front splits "asp.net" and "vc++" into words of their own.
SPELLED = (("c++", " cplusplus"), ("c#", " csharp"), (".net", " dotnet"))
# Skills usually written at the end of another word, which a word-start search would miss.
_ALSO = {
    "sql": ("mysql", "postgresql", "nosql", "mssql", "plsql", "tsql"),
    "js": ("nodejs", "reactjs", "nextjs", "vuejs", "expressjs", "angularjs"),
}


def _simple() -> ColumnElement[str]:
    return literal_column("'simple'::regconfig")


def description_document(
    col: ColumnElement[str] | InstrumentedAttribute[str],
) -> ColumnElement[object]:
    # Slashes and dots split words, so "TypeScript/Node/React" and "Node.js" are found by their
    # parts (Postgres would read each as one path or file name).
    # Constants are written into the SQL, not sent as parameters: a prepared statement's
    # generic plan wouldn't know them and couldn't use the index.
    text: ColumnElement[str] = func.lower(func.left(col, literal_column(str(SEARCH_DOC_CHARS))))
    for symbol, word in SPELLED:
        text = func.replace(text, literal_column(f"'{symbol}'"), literal_column(f"'{word}'"))
    text = func.translate(text, literal_column("'/.'"), literal_column("'  '"))
    return func.to_tsvector(_simple(), text)


def spell_out(term: str) -> str:
    """A search term written the way the document is (`description_document`)."""
    term = term.lower()
    for symbol, word in SPELLED:
        term = term.replace(symbol, word)
    return term


def _word_query(word: str) -> str:
    forms = (word, *_ALSO.get(word, ()))
    return " | ".join(f"{f}:*" for f in forms)


def mentions(term: str) -> ColumnElement[bool]:
    """A job whose title, company, place or description mentions the term. Short columns are
    matched anywhere in the text; descriptions by words starting with the term's words
    ("develop" finds "developer"), through the index."""
    like = f"%{escape_like(term)}%"
    found = [
        Job.role.ilike(like, escape="\\"),
        Job.company.ilike(like, escape="\\"),
        place_clause(term),
    ]
    if words := _WORD.findall(spell_out(term)):
        other = aliased(Job)
        query = func.to_tsquery(_simple(), " & ".join(f"({_word_query(w)})" for w in words))
        found.append(
            Job.id.in_(
                select(other.id).where(description_document(other.description).op("@@")(query))
            )
        )
    else:
        # A lone letter ("R"): nothing the index can look up, so read the descriptions (slow,
        # but rare).
        found.append(Job.description.ilike(like, escape="\\"))
    return or_(*found)


# Phrases first, so "full time" isn't read as two search words.
_KIND_WORDS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"\b(new[\s-]?grads?|entry[\s-]?level|full[\s-]?time|freshers?|fresher jobs?)\b", re.I
        ),
        "fresher",
    ),  # fmt: skip
    (re.compile(r"\b(internships?|interns?)\b", re.I), "internship"),
    (re.compile(r"\b(experienced|lateral)\b", re.I), "experienced"),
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
    if len(named) == 1:
        kind = named.pop()
    elif named == {"internship", "fresher"}:
        kind = "early"  # "intern or fresher" asks for both
    elif named:
        kind = "" if "internship" in named else "full_time"
    if _REMOTE_WORDS.search(text):
        text = _REMOTE_WORDS.sub(" ", text)
        workplace = "remote"
    return Query([t.lower() for t in text.split()[:MAX_TERMS]], kind, workplace)


def asks_at_most(max_years: int) -> ColumnElement[bool]:
    """Jobs asking for at most this many years of experience, or not saying."""
    return or_(Job.min_years.is_(None), Job.min_years <= max_years)


def title_rank(terms: list[str]) -> ColumnElement[int]:
    """0 when the title has every search word, 1 when it has some, else 2: "React Developer"
    comes before a job that mentions React once."""
    if not terms:
        return literal_column("0")
    hits = [Job.role.ilike(f"%{escape_like(t)}%", escape="\\") for t in terms]
    return case((and_(*hits), 0), (or_(*hits), 1), else_=2)


def kind_clause(kind: str) -> ColumnElement[bool] | None:
    internship = Job.job_type == "internship"
    fresher = and_(Job.job_type == "full_time", Job.level.in_(FRESHER_LEVELS))
    if kind == "experienced":
        return and_(Job.job_type == "full_time", Job.level.not_in(NOT_EXPERIENCED_LEVELS))
    if kind == "early":
        return or_(internship, fresher)
    if kind == "fresher":
        return fresher
    return Job.job_type == kind if kind else None


def kind_matches(job: Job, kind: str) -> bool:
    """`kind_clause` for one job in memory (saved-search alerts)."""
    fresher = job.job_type == "full_time" and (job.level or "") in FRESHER_LEVELS
    if kind == "experienced":
        return job.job_type == "full_time" and (job.level or "") not in NOT_EXPERIENCED_LEVELS
    if kind == "early":
        return job.job_type == "internship" or fresher
    if kind == "fresher":
        return fresher
    return not kind or job.job_type == kind
