"""Turn messy listing fields into comparable values."""

import html
import re
from datetime import UTC, datetime
from urllib.parse import urlsplit, urlunsplit

from selectolax.lexbor import LexborHTMLParser as HTMLParser

_COMPANY_SUFFIXES = re.compile(
    r"\b(private limited|pvt\.? ?ltd\.?|limited|ltd\.?|llp|inc\.?|incorporated|llc|corp\.?|"
    r"corporation|co\.?|gmbh|plc|technologies|technology|software|solutions|labs?|india|"
    r"services)\b",
    re.I,
)
_CITY_ALIASES = {
    "bengaluru": "bangalore",
    "gurugram": "gurgaon",
    "bombay": "mumbai",
    "new delhi": "delhi",
    "navi mumbai": "mumbai",
    "noida": "noida",
    "madras": "chennai",
    "calcutta": "kolkata",
}
_REMOTE = re.compile(r"\b(remote|work from home|wfh|telecommute|anywhere)\b", re.I)
_HYBRID = re.compile(r"\bhybrid\b", re.I)


def text_from_html(value: str, *, unescape_first: bool = False) -> str:
    if not value:
        return ""
    if unescape_first:  # Greenhouse double-encodes its HTML
        value = html.unescape(value)
    tree = HTMLParser(value)
    for br in tree.css("br"):
        br.replace_with("\n")
    text = tree.text(separator="\n") if tree.body else value
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line)[:20_000]


def _simplify(value: str) -> str:
    return re.sub(r"[^a-z0-9+#]+", " ", value.lower()).strip()


def normalize_company(name: str) -> str:
    out = _simplify(_COMPANY_SUFFIXES.sub(" ", name))
    return out or _simplify(name)


_ROLE_NOISE = {
    "remote", "hybrid", "onsite", "on", "site", "wfh", "work", "from", "home", "position",
    "opening", "role", "opportunity", "vacancy", "india", "the", "a", "an", "and", "of", "for",
    "in", "at", "immediate", "joiner", "joiners", "urgent", "hiring",
}  # fmt: skip


def normalize_role(role: str) -> str:
    role = re.sub(r"\binternship\b", "intern", role, flags=re.I)
    words = [
        w
        for w in _simplify(role).split()
        if w not in _ROLE_NOISE and not re.fullmatch(r"20\d\d", w)
    ]
    # "Intern - Backend" and "Backend Intern" are the same opening.
    return " ".join(sorted(words))


def city_of(location: str, workplace: str) -> str:
    if workplace == "remote":
        return "remote"
    first = re.split(r"[,/|;]| - ", location.lower())[0].strip()
    first = re.sub(r"\(.*?\)", "", first).strip()
    return _CITY_ALIASES.get(first, _simplify(first))


def detect_workplace(*texts: str | None) -> str:
    joined = " ".join(t for t in texts if t)
    if _HYBRID.search(joined):
        return "hybrid"
    if _REMOTE.search(joined):
        return "remote"
    return "onsite" if joined.strip() else "unknown"


INTERN_TITLE = re.compile(
    r"\bintern(ship)?s?\b|\btrainee\b|\bapprentice|\bpraktikum|\bworking student\b|\bwerkstudent",
    re.I,
)


def infer_job_type(role: str, *hints: str | None) -> str:
    joined = " ".join(h for h in hints if h).lower()
    if INTERN_TITLE.search(f"{role} {joined}"):
        return "internship"
    if re.search(r"part[\s_-]?time", joined):
        return "part_time"
    if re.search(r"contract|freelance|temporary", joined):
        return "contract"
    return "full_time"


def parse_stipend(text: str) -> tuple[int | None, int | None]:
    """INR per month as (min, max). Unpaid → (0, 0). Unknown/non-INR → (None, None)."""
    t = text.lower().replace(",", "")
    if not t.strip():
        return None, None
    if "unpaid" in t or re.fullmatch(r"\s*(₹|rs\.?|inr)?\s*0\s*(/\s*month)?\s*", t):
        return 0, 0
    if not re.search(r"₹|\brs\.?|\binr\b|lpa|lakh", t):
        return None, None
    # A unit written once applies to the whole range: "6-8 LPA", "10-15k".
    range_unit = re.search(r"\d\s*(k|lpa|lakhs?|l)\b", t)
    default_unit = range_unit.group(1) if range_unit else ""
    nums: list[float] = []
    lakhs = False
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(k|lpa|lakhs?|l)?\b", t):
        value, unit = float(m.group(1)), m.group(2) or default_unit
        if unit == "k":
            value *= 1_000
        elif unit in ("lpa", "lakh", "lakhs", "l"):
            value *= 100_000
            lakhs = True
        nums.append(value)
    if not nums:
        return None, None
    if "lump sum" in t:
        return None, None  # one-off amount; can't be compared per month
    monthly = re.search(r"/\s*(month|mo)\b|per\s+month|monthly|a month", t)
    yearly = re.search(r"/\s*(year|annum|yr)\b|per\s+(annum|year)|\bpa\b|lpa|annual|yearly", t)
    # Salaries in lakh are yearly unless the text says otherwise ("8 lakhs CTC").
    if yearly or (lakhs and not monthly):
        nums = [n / 12 for n in nums]
    if re.search(r"/\s*week|per week", t):
        nums = [n * 4.33 for n in nums]
    lo, hi = min(nums), max(nums)
    return int(lo), int(hi)


_PAY_LINE = re.compile(
    r"[^\n.]*\b(stipend|salary|compensation|ctc|pay)\b[^\n]*?(₹|\brs\.?|\binr\b)\s*[\d,.]+[^\n.]*",
    re.I,
)


def stipend_from_text(text: str) -> tuple[int | None, int | None]:
    """Find a stated stipend/salary in free text, e.g. "Monthly stipend of ₹25,000."."""
    m = _PAY_LINE.search(text[:20_000])
    if not m:
        return None, None
    line = m.group(0)
    if re.search(r"per\s+month|monthly|/\s*month|a month", line, re.I) is None and re.search(
        r"per\s+(annum|year)|annual|yearly|/\s*year|lpa|ctc", line, re.I
    ):
        line += " /year"
    return parse_stipend(line)


def parse_duration_months(text: str) -> int | None:
    m = re.search(r"(\d+)\s*(month|week)", text.lower())
    if not m:
        return None
    n = int(m.group(1))
    return n if m.group(2) == "month" else max(1, round(n / 4.33))


def parse_deadline(value: str | int | float | None) -> datetime | None:
    """A closing date. A bare date ("2026-12-03") means applications are open all that day,
    so it becomes its last second, not its first (which would hide the job a day early)."""
    if isinstance(value, str) and re.fullmatch(r"\s*\d{4}-\d{2}-\d{2}\s*", value):
        day = parse_datetime(value.strip())
        return day.replace(hour=23, minute=59, second=59) if day else None
    return parse_datetime(value)


def parse_datetime(value: str | int | float | None) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, int | float):  # epoch milliseconds (Lever)
        return datetime.fromtimestamp(value / 1000, tz=UTC)
    try:
        # "…Z" (ISO) and "2026-12-03 13:26:40 UTC" (Recruitee) both mean UTC.
        text = str(value).strip().removesuffix(" UTC").replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


ATS_HOSTS = (
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "workable.com",
    "smartrecruiters.com",
    "myworkdayjobs.com",
    "docs.google.com/forms",
    "forms.gle",
    "typeform.com",
    "zohorecruit",
    "keka.com",
    "darwinbox",
)


def apply_kind_for(url: str) -> str:
    low = url.lower()
    if low.startswith("mailto:"):
        return "email"
    if "internshala.com" in low or "naukri.com" in low or "linkedin.com" in low:
        return "portal"
    if any(host in low for host in ATS_HOSTS):
        return "ats_form"
    return "external"


_TRACKING_PARAMS = re.compile(
    r"^(utm_\w+|ref|refid|referrer|source|src|gh_src|lever-source|lever-origin|fbclid|gclid|"
    r"trk|trackingid|campaign|medium|mc_\w+|_hs\w+)$",
    re.I,
)


def normalize_url(url: str) -> str:
    """For comparing apply links across sites. Drops tracking parameters, fragment and
    trailing slash, but keeps identifying parameters such as `?gh_jid=123`."""
    if url.lower().startswith("mailto:"):
        return url.lower().split("?")[0]
    parts = urlsplit(url)
    query = "&".join(
        sorted(
            pair for pair in parts.query.split("&")
            if pair and not _TRACKING_PARAMS.match(pair.split("=", 1)[0])
        )
    )  # fmt: skip
    return urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower().removeprefix("www."), parts.path.rstrip("/"),
         query, "")
    )  # fmt: skip


def safe_url(url: str, *, allow_mailto: bool = False) -> str:
    """Listings are untrusted: only link schemes that can't run code in the student's browser."""
    url = url.strip()
    scheme = urlsplit(url).scheme.lower()
    if scheme in ("http", "https") or (allow_mailto and scheme == "mailto"):
        return url
    return ""


def canonical_key(company_norm: str, role_norm: str, city: str) -> str:
    return f"{company_norm}|{role_norm}|{city}"


# --- Experience level ------------------------------------------------------------------------

_WORDS = {
    w: i
    for i, w in enumerate(
        ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
    )
}
_NUM = rf"(\d{{1,2}}|{'|'.join(list(_WORDS)[1:])})"
_YRS = r"(?:years?|yrs?)\b"
_TO = r"\s*\+?\s*(?:(?:-|–|to)\s*\d{1,2}\s*\+?\s*)?"
_EXPERIENCE = re.compile(
    rf"\b{_NUM}{_TO}{_YRS}[^.\n]{{0,40}}\b(?:experience|exp)\b"  # 3+ years of relevant experience
    rf"|\b(?:experience|exp)\b\s*(?:of|:|-|–|required)?\s*(?:at least|minimum|min\.?)?\s*"
    rf"{_NUM}{_TO}{_YRS}"  # Experience: 3-5 years
    rf"|\b(?:at least|minimum(?:\s+of)?|min\.)\s*{_NUM}{_TO}{_YRS}"  # at least 2 years
    rf"|\b{_NUM}\s*\+\s*{_YRS}"  # 8+ years building ...
    rf"|\b{_NUM}{_TO}{_YRS}\s+(?:of|in|building|working|developing|designing|leading|hands)\b",
    re.I,
)
_ABOUT_COMPANY = re.compile(r"\b(we|we've|our|company|founded|over the (past|last)|since)\b", re.I)


def required_years(text: str) -> int | None:
    """Years of experience a listing asks for: the bottom of a range ("3-5 years" is 3), the
    largest such ask in the text. None when it doesn't say. Statements about the company
    ("we have 10 years of experience") don't count."""
    years: int | None = None
    for m in _EXPERIENCE.finditer(text[:20_000]):
        if _ABOUT_COMPANY.search(text[max(0, m.start() - 30) : m.start()]):
            continue
        raw = next(g for g in m.groups() if g)
        n = _WORDS.get(raw.lower()) if not raw.isdigit() else int(raw)
        if n is not None and n <= 30:
            years = n if years is None else max(years, n)
    return years


# Titles that settle the level on their own. Strong seniority beats entry words ("Associate
# Director" is a lead role); entry words beat the weak ones ("Associate Product Manager" is entry).
_LEAD_TITLE = re.compile(
    # "Member of Technical Staff" is the plain engineer title at some companies, not a staff role.
    r"\b((?<!technical )staff|principal|director|head|vp|vice president|architect|chief"
    r"|distinguished)\b",
    re.I,
)
_SENIOR_TITLE = re.compile(
    r"\b(senior|sr\.?|founding|iii|iv|(sde|swe|engineer|developer|scientist|analyst)[\s-]*(3|4))\b",
    re.I,
)
_MID_TITLE = re.compile(
    r"\b(mid[\s-]*level|intermediate|ii|(sde|swe|engineer|developer|scientist|analyst)[\s-]*2)\b",
    re.I,
)
_ENTRY_TITLE = re.compile(
    r"\b(new[\s-]*grad(uate)?s?|graduate|fresher?s?|entry[\s-]*level|junior|jr\.?|early[\s-]*career|"
    r"campus|university|associate|(sde|swe|engineer|developer|analyst)[\s-]*(i|1))\b(?![\s-]*(i|v)\b)",
    re.I,
)
_LEADS = re.compile(r"\b(lead|manager)\b", re.I)
# Entry-level even with "manager" in the title: an associate product or program manager.
_ENTRY_MANAGER = re.compile(r"\b(associate (product|program) manager|apm)\b", re.I)
SENIOR_TITLE = re.compile(f"{_LEAD_TITLE.pattern}|{_SENIOR_TITLE.pattern}|{_LEADS.pattern}", re.I)

LEVELS = ("intern", "entry", "mid", "senior", "lead")
# The least experience each level usually means, for listings that don't state years.
LEVEL_FLOOR_YEARS = {"intern": 0, "entry": 0, "mid": 2, "senior": 5, "lead": 8}


def level_from_years(years: int) -> str:
    if years >= 8:
        return "lead"
    if years >= 5:
        return "senior"
    return "mid" if years >= 2 else "entry"


def level_of(role: str, description: str, job_type: str) -> str:
    """intern | entry (0-1 years) | mid (2-4) | senior (5-7) | lead (8+, or staff, principal,
    director and the like), or "" when the listing doesn't say."""
    if job_type == "internship":
        return "intern"
    if _LEAD_TITLE.search(role):
        return "lead"
    if _SENIOR_TITLE.search(role):
        return "senior"
    if _MID_TITLE.search(role):
        return "mid"
    if _LEADS.search(role) and not _ENTRY_MANAGER.search(role):
        return "senior"  # "Associate Manager" manages people
    if _ENTRY_TITLE.search(role):
        return "entry"
    # Some titles carry the ask: "Growth Manager (Experience: 6-9 yrs)".
    years = required_years(f"{role}\n{description}")
    return "" if years is None else level_from_years(years)


def min_years_of(role: str, description: str, job_type: str) -> int | None:
    """Years of experience a listing asks for, from its title and description."""
    return None if job_type == "internship" else required_years(f"{role}\n{description}")
