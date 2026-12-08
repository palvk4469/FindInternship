"""Can this student apply? Read from what the listing says about CGPA, branch and batch.

Three honest answers: "yes" when the listing states a rule and the student meets it, "no" when
the student clearly doesn't, and "unknown" when the listing is silent or the rule can't be
compared. "Unknown" is never shown as "you qualify". CGPA and branch only warn: a wrong parse
must never hide a good job (the batch year already filters, in `filters.py`).
"""

import re
from dataclasses import dataclass, field
from typing import Any, Literal

from app.schemas.preferences import PreferencesData
from app.schemas.profile import ProfileFacts
from app.services.matching.filters import batch_years
from app.sources.normalize import required_years

Status = Literal["yes", "no", "unknown"]

_SCHOOL = re.compile(
    r"\bclass\b|\bxii?\b|\b1[02]th\b|\bssc\b|\bhsc\b|\bcbse\b|\bicse\b|senior secondary|"
    r"higher secondary|\bsecondary\b|\bdiploma\b",
    re.I,
)
_CGPA_WORD = r"(?:cgpa|c\.g\.p\.a|gpa|cpi)"
_JOB_CGPA = re.compile(
    rf"\b{_CGPA_WORD}\b[^.\n\d%]{{0,25}}(\d{{1,2}}(?:\.\d{{1,2}})?)(?!\d)(?!\s*%)"
    rf"|(\d{{1,2}}(?:\.\d{{1,2}})?)\s*(?:\+|and above|or above|or more)?\s*{_CGPA_WORD}\b",
    re.I,
)
_JOB_PERCENT = re.compile(
    r"(\d{2}(?:\.\d+)?)\s*%\s*(?:and above|or above|or more|\+|aggregate|throughout|marks|"
    r"in (?:10th|12th|graduation|b\.?tech|engineering))"
    r"|(?:minimum|at least|min\.?|aggregate of|above)\s*(?:of\s*)?(\d{2}(?:\.\d+)?)\s*%",
    re.I,
)
_STUDENT_CGPA = re.compile(
    rf"{_CGPA_WORD}[^\d]{{0,5}}(\d{{1,2}}(?:\.\d+)?)(?:\s*/\s*(\d+))?|(\d{{1,2}}(?:\.\d+)?)\s*/\s*10\b",
    re.I,
)
_ANY_BRANCH = re.compile(r"any\s+(branch|stream|discipline|degree)|all\s+(branches|streams)", re.I)
_BRANCH_SENTENCE = re.compile(
    r"b\.?\s?tech|b\.?\s?e\b|bachelor|degree|branch|stream|discipline|pursuing", re.I
)
# "a degree in computer science or a related field" lets other branches in.
_OR_RELATED = re.compile(
    r"related\s+(\w+\s+)?(field|discipline|area|subject|degree|technical)|equivalent|"
    r"similar\s+field|preferabl\w*|other\s+(\w+\s+)?(fields?|disciplines?|degrees?)|"
    r"relevant\s+(field|discipline|degree)|or\s+a\s+technical",
    re.I,
)

# Words that mean each branch, so "CSE" and "Computer Science and Engineering" agree.
BRANCHES: dict[str, re.Pattern[str]] = {
    # Acronyms must be capitals, or the pronoun "it" and the word "me" would match.
    "computer science or IT": re.compile(
        r"(?-i:\bCSE\b|\bIT\b|\bMCA\b|\bBCA\b)|computer\s+(science|engineering)|"
        r"information\s+technology|software\s+engineering|artificial\s+intelligence|"
        r"data\s+science|machine\s+learning",
        re.I,
    ),
    "electronics": re.compile(
        r"(?-i:\bECE\b|\bEEE\b)|electronics|communication\s+engineering", re.I
    ),
    "electrical": re.compile(r"(?-i:\bEEE\b)|electrical", re.I),
    "mechanical": re.compile(r"(?-i:\bME\b)\s+(?:branch|stream)|mechanical|automobile", re.I),
    "civil": re.compile(r"\bcivil\b|structural\s+engineering", re.I),
}


@dataclass
class Eligibility:
    status: Status = "unknown"
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status, "notes": self.notes}


def student_cgpa(facts: ProfileFacts) -> float | None:
    """The CGPA on the degree being studied, on a 10-point scale."""
    for edu in facts.education:
        if _SCHOOL.search(edu.degree) or not edu.grade:
            continue
        m = _STUDENT_CGPA.search(edu.grade)
        if not m:
            continue
        value = float(m.group(1) or m.group(3))
        scale = float(m.group(2)) if m.group(2) else 10.0
        if scale == 4:
            value *= 2.5
        if 0 < value <= 10:
            return value
    return None


def _branches_in(text: str) -> set[str]:
    return {name for name, pattern in BRANCHES.items() if pattern.search(text)}


def student_branches(facts: ProfileFacts) -> set[str]:
    for edu in facts.education:
        if _SCHOOL.search(edu.degree):
            continue
        found = _branches_in(f"{edu.field} {edu.degree}")
        if found:
            return found
    return set()


def required_cgpa(text: str) -> float | None:
    values = []
    for m in _JOB_CGPA.finditer(text):
        v = float(m.group(1) or m.group(2))
        if 4 <= v <= 10:
            values.append(v)
    return min(values) if values else None  # "6.0, 7.5 for core roles": the lowest still applies


def required_percent(text: str) -> float | None:
    values = [float(m.group(1) or m.group(2)) for m in _JOB_PERCENT.finditer(text)]
    return min((v for v in values if 35 <= v <= 95), default=None)


def required_branches(text: str) -> set[str]:
    if _ANY_BRANCH.search(text):
        return set()
    found: set[str] = set()
    for sentence in re.split(r"\.\s+|\n|;", text):  # not on the dots inside "B.Tech"
        if _BRANCH_SENTENCE.search(sentence) and not _OR_RELATED.search(sentence):
            found |= _branches_in(sentence)
    return found


def plural(n: int) -> str:
    return f"{n} year{'' if n == 1 else 's'}"


# From this many years, a job meant for freshers is probably not what someone wants.
OVERQUALIFIED_FROM = 5


def check_eligibility(description: str, facts: ProfileFacts, prefs: PreferencesData) -> Eligibility:
    notes: list[str] = []
    met: list[str] = []
    undecided = False
    blocked = False

    years = batch_years(description)
    if years and prefs.graduation_year:
        if prefs.graduation_year in years:
            met.append(f"Open to the {prefs.graduation_year} batch")
        else:
            blocked = True
            notes.append(
                f"For the {', '.join(map(str, sorted(years)))} batch, not {prefs.graduation_year}"
            )

    want = required_cgpa(description)
    mine = student_cgpa(facts)
    if want is not None:
        if mine is None:
            undecided = True
            notes.append(f"Asks for CGPA {want:g}+. Add yours to your profile to check")
        elif mine + 1e-9 >= want:
            met.append(f"Your CGPA {mine:g} meets the {want:g} asked for")
        else:
            blocked = True
            notes.append(f"Asks for CGPA {want:g}+, and yours is {mine:g}")
    elif (pct := required_percent(description)) is not None:
        undecided = True
        notes.append(f"Asks for {pct:g}% marks. Check yours against it")

    branches = required_branches(description)
    mine_branches = student_branches(facts)
    if branches:
        names = " / ".join(sorted(branches))
        if not mine_branches:
            undecided = True
            notes.append(f"Asks for {names}. Add your branch to your profile to check")
        elif mine_branches & branches:
            met.append(f"Your branch fits ({names})")
        else:
            blocked = True
            notes.append(f"Asks for {names}, and your degree looks different")

    asked = required_years(description)
    have = prefs.experience_years or 0
    if asked is None:
        pass
    elif asked == 0:
        if have >= OVERQUALIFIED_FROM:
            undecided = True
            notes.append(f"Meant for freshers, and you have {plural(have)} of experience")
        else:
            met.append("Open to freshers")
    elif asked <= have:
        met.append(f"Fits your {plural(have)} of experience")
    elif have == 0 and asked == 1:
        undecided = True
        notes.append("Asks for about a year of experience. Internships and projects can count")
    elif asked == have + 1:
        undecided = True
        notes.append(f"Asks for {plural(asked)}, and you have {have}. Worth a try if you're close")
    else:
        blocked = True
        notes.append(f"Asks for {plural(asked)}, and you have {have}")

    if blocked:
        return Eligibility("no", notes)
    if undecided:
        return Eligibility("unknown", notes)
    if met:
        return Eligibility("yes", met)
    return Eligibility("unknown", ["The listing doesn't say who can apply"])
