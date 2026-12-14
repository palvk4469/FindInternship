"""Read a plain sentence as job filters: "react internships near pune above 20k this week" is
React, internships, Pune, ₹20,000+ a month, posted in the last 7 days.

Written for students who won't learn a search syntax: Hindi-English words, rupee shorthand
("20k", "5 lpa", "hazar") and small spelling slips all work. No AI and no database: rules over a
few word lists, so it is instant and free. `services/ask.py` adds AI only for what's left over.
"""

import difflib
import re
from dataclasses import dataclass, field

from app.services.places import CITIES

MAX_TERMS = 6


@dataclass
class Query:
    terms: list[str] = field(default_factory=list)
    kind: str = ""
    workplace: str = ""
    location: str = ""  # a City key ("bengaluru") or a place as typed ("jaipur")
    min_pay: int | None = None  # ₹ a month
    max_years: int | None = None
    max_age_days: int | None = None
    paid_only: bool = False
    near_me: bool = False  # "near me": the caller fills `location` from the profile
    fixed: list[tuple[str, str]] = field(default_factory=list)  # spelling slips: (typed, read)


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
    (re.compile(r"\bpart[\s-]?time\b", re.I), "part_time"),
    (re.compile(r"\b(contract|freelance)\b", re.I), "contract"),
]
_REMOTE_WORDS = re.compile(r"\b(remote|wfh|work[\s-]from[\s-]home|ghar se)\b", re.I)

# Other cities students ask for, matched as typed (the City filter lists the big ones).
OTHER_CITIES = (
    "jaipur", "indore", "bhopal", "lucknow", "chandigarh", "mohali", "nagpur", "surat",
    "vadodara", "coimbatore", "trivandrum", "thiruvananthapuram", "visakhapatnam", "vizag",
    "bhubaneswar", "guwahati", "patna", "ranchi", "mysore", "mysuru", "mangalore", "mangaluru",
    "nashik", "goa", "dehradun", "kanpur", "varanasi", "raipur", "itanagar", "shillong",
    "madurai", "vijayawada", "nagercoil", "jodhpur", "udaipur", "amritsar", "ludhiana",
)  # fmt: skip
_CITY_OF = {name: key for key, names in CITIES.items() for name in names}
_ALL_PLACES = (*_CITY_OF, *OTHER_CITIES)
_PLACE_PHRASES = [
    (re.compile(r"\b(?:new delhi|delhi[\s-]?ncr|ncr)\b"), "delhi-ncr"),
    (re.compile(r"\bnavi mumbai\b"), "mumbai"),
]
_NEAR_ME = re.compile(
    r"\b(near me|nearby|close to me|around me|mere paas|mere pass|near my place)\b"
)

# Rupees. "per month" / "a year" decide how a figure is read; lakh figures are yearly by default.
_MONTHLY = r"(?:\s*(?:per|a|/|p\.?)\s*(?:month|mo|mahina|m)\b|\s*pm\b|\s*monthly\b)"
_YEARLY = r"(?:\s*(?:per|a|/|p\.?)\s*(?:annum|year|yr|a)\b|\s*pa\b|\s*yearly\b|\s*ctc\b)"
_PAY_CUE = (
    r"(?:(?:above|over|more than|at ?least|min(?:imum)?|starting|from|salary|stipend|pay(?:ing)?|"
    r"ctc|package|of|>|=)\s*)*"
)
_PLUS = r"(?:\s*(?:\+|plus|or more|and above|& above|se (?:upar|zyada|jyada)|minimum))*"
_LAKH = re.compile(
    rf"{_PAY_CUE}₹?\s*(\d+(?:\.\d+)?)\s*(?:lpa|lakhs?|lacs?|lac)\b{_PLUS}({_MONTHLY}|{_YEARLY})?{_PLUS}"
)
_THOUSAND = re.compile(
    rf"{_PAY_CUE}₹?\s*(\d+(?:\.\d+)?)\s*(?:k|thousand|hazar|hazaar|hajar)\b{_PLUS}({_MONTHLY}|{_YEARLY})?{_PLUS}"
)
_RUPEES = re.compile(rf"(?:{_PAY_CUE}₹\s*|(?:above|over|more than|at ?least|min(?:imum)?|"
                     rf"salary|stipend|pay(?:ing)?)\s+₹?\s*)(\d[\d,]{{2,}})(?:\s*/-)?{_PLUS}"
                     rf"({_MONTHLY}|{_YEARLY})?{_PLUS}")  # fmt: skip
_PAID = re.compile(r"\b(paid|with stipend|stipend wali|stipend)\b")

_YEARS_RANGE = re.compile(
    r"\b(\d{1,2})\s*(?:-|to|–)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?|saal)\b(?:\s*(?:of\s+)?(?:experience|exp))?"
)
_YEARS = re.compile(
    r"\b(?:up ?to\s+|max(?:imum)?\s+|under\s+|less than\s+)?(\d{1,2})\s*\+?\s*"
    r"(?:years?|yrs?|saal)\b"
    r"(?:\s*(?:of\s+)?(?:experience|exp|ka experience))?"
)
_NO_EXPERIENCE = re.compile(
    r"\b(no|without|zero|0)\s+(?:work\s+)?(?:experience|exp)\b|\bbina experience\b"
)

_FRESHNESS: list[tuple[re.Pattern[str], int]] = [
    (re.compile(r"\b(?:posted\s+)?(?:in\s+the\s+)?(?:last|past|pichle)\s+(\d{1,3})\s+days?\b"), 0),
    (re.compile(r"\b(?:posted\s+)?(?:today|aaj|aaj ki|since yesterday)\b"), 1),
    (re.compile(r"\b(?:posted\s+)?yesterday\b"), 2),
    (re.compile(r"\b(?:posted\s+)?(?:this|last|past|is)\s+(?:week|hafte|hafta)\b"), 7),
    (re.compile(r"\b(?:posted\s+)?(?:this|last|past|is)\s+(?:month|mahine|mahina)\b"), 30),
    (re.compile(r"\b(?:new|newest|latest|recent|fresh)\b"), 7),
]

# Words that carry no search meaning, in English and Hindi-English.
_FILLER_WORDS = """
find show get give search searching look looking list want need needed please plz pls can
could you me i my am is are be was the a an and or to for of with on at in into about by
from near around within any all some every best good top new related relevant like kind
type sort something stuff thing things job jobs naukri naukriyan opening openings role
roles position positions vacancy vacancies opportunity opportunities work working career
careers hiring company companies india indian mujhe chahiye chaiye chahie wali wala wale
ke ki ka ko liye koi mein mai hai hain ho do dikhao dikha batao bata dhundo dhundho sab
saare which that what where also only just posted post salary stipend pay paying package
ctc lpa experience exp years year yrs yr above over more than least minimum min upto up
under batch passout passouts graduate graduates graduating students student
"""
FILLER = frozenset(_FILLER_WORDS.split())

# Skills often mistyped. A word within one or two letters of one is read as it.
SKILLS = (
    "python", "java", "javascript", "typescript", "react", "angular", "django", "flask",
    "fastapi", "spring", "android", "flutter", "kotlin", "swift", "figma", "excel", "tableau",
    "powerbi", "marketing", "sales", "design", "designer", "analyst", "analytics", "developer",
    "engineer", "frontend", "backend", "fullstack", "devops", "docker", "kubernetes", "golang",
    "machine", "learning", "data", "science", "content", "writing", "finance", "accounting",
    "graphic", "product", "management", "research", "embedded", "electronics", "mechanical",
    "civil", "electrical", "cybersecurity", "security", "testing", "blockchain", "nodejs",
    "mongodb", "postgresql", "mysql", "unity", "photoshop", "video", "editing", "operations",
    "recruiter", "teaching", "tutor", "support", "customer", "business", "consultant",
)  # fmt: skip
_KNOWN = frozenset((*SKILLS, *_ALL_PLACES, *FILLER))


def _close(word: str, options: tuple[str, ...]) -> str | None:
    if len(word) < 5 or word in _KNOWN:
        return None
    found = difflib.get_close_matches(word, options, n=1, cutoff=0.8)
    return found[0] if found else None


def _rupees(number: str) -> float:
    return float(number.replace(",", ""))


def _read_pay(text: str) -> tuple[str, int | None]:
    """The first rupee figure in the text, as ₹ a month, with its words removed."""
    for pattern, unit, yearly_default in ((_LAKH, 100_000, True), (_THOUSAND, 1_000, False),
                                          (_RUPEES, 1, False)):  # fmt: skip
        if m := pattern.search(text):
            amount = _rupees(m.group(1)) * unit
            period = (m.group(2) or "").strip()
            yearly = bool(re.search(r"annum|year|yr|pa\b|yearly|ctc|/\s*a\b|per a\b", period))
            monthly = bool(period) and not yearly
            if yearly or (yearly_default and not monthly):
                amount /= 12
            return text[: m.start()] + " " + text[m.end() :], round(amount)
    return text, None


def understand(text: str, kind: str = "", workplace: str = "") -> Query:
    """Split a search box sentence into the filters it names and the words left to search for.
    A word the student typed beats the filter left at its default."""
    q = Query(kind=kind, workplace=workplace)
    t = " " + text.lower().replace("rs.", "₹").replace("inr", "₹") + " "
    t = re.sub(r"\brs\b", "₹", t)

    # Place before freshness, so "New Delhi" isn't read as "new jobs".
    if _NEAR_ME.search(t):
        q.near_me = True
        t = _NEAR_ME.sub(" ", t)
    for pattern, key in _PLACE_PHRASES:
        if pattern.search(t):
            q.location = key
            t = pattern.sub(" ", t)

    if m := _YEARS_RANGE.search(t):
        q.max_years = int(m.group(2))
        t = t[: m.start()] + " " + t[m.end() :]
    elif m := _YEARS.search(t):
        q.max_years = int(m.group(1))
        t = t[: m.start()] + " " + t[m.end() :]
    no_experience = bool(_NO_EXPERIENCE.search(t))
    t = _NO_EXPERIENCE.sub(" ", t)

    t, q.min_pay = _read_pay(t)
    if _PAID.search(t):
        q.paid_only = True
        t = _PAID.sub(" ", t)

    for pattern, days in _FRESHNESS:
        if m := pattern.search(t):
            q.max_age_days = int(m.group(1)) if days == 0 else days
            t = pattern.sub(" ", t)
            break

    named = set()
    for pattern, word_kind in _KIND_WORDS:
        if pattern.search(t):
            t = pattern.sub(" ", t)
            named.add(word_kind)
    if len(named) == 1:
        q.kind = named.pop()
    elif named == {"internship", "fresher"}:
        q.kind = "early"  # "intern or fresher" asks for both
    elif named:
        q.kind = "" if "internship" in named else "full_time"
    if no_experience:
        if not q.kind:
            q.kind = "early"  # internships and fresher jobs: both need none
        elif q.kind != "internship":
            q.max_years = 1 if q.max_years is None else min(q.max_years, 1)
    if _REMOTE_WORDS.search(t):
        t = _REMOTE_WORDS.sub(" ", t)
        q.workplace = "remote"

    terms = []
    for word in re.findall(r"[^\s,;!?()\"']+", t):
        word = word.rstrip(".:")  # a leading dot stays: ".net"
        if not word or word in FILLER or word in ("₹", "+", "-", "&"):
            continue
        if not q.location and (word in _ALL_PLACES or (city := _close(word, _ALL_PLACES))):
            name = word if word in _ALL_PLACES else city
            assert name is not None
            if name != word:
                q.fixed.append((word, name))
            q.location = _CITY_OF.get(name, name)
            continue
        if fix := _close(word, SKILLS):
            q.fixed.append((word, fix))
            word = fix
        terms.append(word)
    q.terms = terms[:MAX_TERMS]
    return q
