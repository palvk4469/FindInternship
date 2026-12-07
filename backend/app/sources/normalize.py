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


def infer_job_type(role: str, *hints: str | None) -> str:
    joined = " ".join(h for h in hints if h).lower()
    if re.search(r"\bintern(ship)?s?\b|\btrainee\b|\bapprentice", f"{role} {joined}", re.I):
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
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(k|lpa|lakhs?|l)?\b", t):
        value, unit = float(m.group(1)), m.group(2) or default_unit
        if unit == "k":
            value *= 1_000
        elif unit in ("lpa", "lakh", "lakhs", "l"):
            value = value * 100_000 / 12  # per year → per month
        nums.append(value)
    if not nums:
        return None, None
    if "lump sum" in t:
        return None, None  # one-off amount; can't be compared per month
    if re.search(r"/\s*(year|annum)|per annum|\bpa\b|lpa", t) and "lpa" not in t:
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
