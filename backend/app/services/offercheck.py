"""Red flags in a pasted internship offer, message or listing.

A rule engine, not an AI and not a verdict: it looks only at the text it's given, never opens a
link (that would let anyone use this to probe other sites), and says "no red flags found",
never "safe". Scams that don't match a rule will get through, so the advice always includes
checking the company yourself.
"""

import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

from app.sources.scam import FREE_MAIL, flags_for

Level = Literal["high", "medium", "low"]
Verdict = Literal["risky", "concerns", "none", "too_short"]

MIN_CHARS = 40
MAX_CHARS = 6000


@dataclass(frozen=True)
class Finding:
    id: str
    level: Level
    title: str
    why: str


@dataclass(frozen=True)
class CheckResult:
    verdict: Verdict
    headline: str
    findings: list[Finding]
    next_steps: list[str]


_FEE = re.compile(
    r"\b(internship|certificate|certification|registration|enrol+ment|onboarding|laptop|"
    r"id\s*card|course|training|verification|security|processing|joining|kit|application)\s+"
    r"(fee|fees|charge|charges|deposit|amount)\b|refundable\s+(security\s+)?(deposit|fee|amount)|"
    r"\b(pay|send|transfer|deposit)\b[^.\n]{0,25}(₹|rs\.?|inr)\s?\d",
    re.I,
)
_UPI = re.compile(
    r"\b[\w.\-]{2,}@(?:ok(?:axis|sbi|hdfcbank|icici)|ybl|ibl|axl|paytm|apl|upi|sbi|axisbank)\b"
    # Being told to pay by UPI, as opposed to a fintech job that merely mentions it.
    r"|\b(you|your|candidates?)\b[^.\n]{0,40}\b(pay|send|transfer)\b[^.\n]{0,40}"
    r"\b(upi|qr|gpay|google\s*pay|phonepe|paytm)\b"
    r"|(^|[.!?\n]\s*)(please\s+)?(pay|send|transfer)\b[^.\n]{0,40}"
    r"\b(upi|qr|gpay|google\s*pay|phonepe|paytm)\b",
    re.I,
)
_SECRETS = re.compile(
    r"\b(share|send|give|tell|provide)\b[^.\n]{0,25}\b(otp|cvv|pin|password)\b", re.I
)
_DOCUMENTS = re.compile(
    r"\b(send|share|upload|submit|provide)\b[^.\n]{0,40}"
    r"\b(aadhaar|aadhar|pan\s*card|bank\s*(account|details)|passbook|debit\s*card)\b",
    re.I,
)
_TASKS = re.compile(
    r"\b(earn|paid|pay|inr|rs\.?)\b[^.\n]{0,20}\bper\s+task\b|\bper\s+task\b[^.\n]{0,20}(₹|\brs\b|\binr\b|\bearn)|"
    r"\bcomplete\s+(simple\s+|easy\s+|daily\s+)?tasks?\b[^.\n]{0,40}\b(earn|paid|income|money)\b|"
    r"\b(like|subscribe)\b[^.\n]{0,40}\bearn\b",
    re.I,
)
_NO_INTERVIEW = re.compile(
    r"\bno\s+interview\b|\bwithout\s+(an?\s+)?interview\b|\bdirect\s+(selection|joining)\b|"
    r"\b(100\s?%|guaranteed)\s+(job|placement|selection|internship)\b",
    re.I,
)
_URGENT = re.compile(
    r"limited\s+seats|last\s+(date|chance)|\bhurry\b|within\s+24\s+hours|"
    r"urgent(ly)?\s+(hiring|required|need)",
    re.I,
)
_EASY_MONEY = re.compile(
    r"\bearn\s+(up\s+to\s+)?(₹|rs\.?|inr)?\s?\d[\d,]*\s*(/|per|a)\s*(day|week|hour)\b|"
    r"\bwork\s+from\s+home\b[^.\n]{0,60}\b(no\s+(experience|skills?)|just\s+a\s+(phone|mobile))",
    re.I,
)
_GOVERNMENT = re.compile(
    r"\b(aicte|ministry\s+of\s+education|government\s+of\s+india|govt\.?\s+of\s+india|"
    r"niti\s+aayog|skill\s+india)\b",
    re.I,
)
_MONTHLY = re.compile(
    r"(?:₹|rs\.?|inr)\s?(\d[\d,]*(?:\.\d+)?)\s*(k|l|lakh|lakhs)?\s*"
    r"(?:/|per|a)\s*(?:month|mo)\b|(?:₹|rs\.?|inr)\s?(\d[\d,]*)\s*(?:pm|monthly)\b",
    re.I,
)
_STUDENT_ROLE = re.compile(r"\b(intern|internship|trainee|fresher|freshers)\b", re.I)
_EMAIL = re.compile(r"[\w.+\-]+@([\w\-]+(?:\.[\w\-]+)+)")
_URL = re.compile(
    r"(?:https?://|www\.)[^\s)>\]\"']+|"
    r"\b(?:bit\.ly|tinyurl\.com|cutt\.ly|rb\.gy|is\.gd|goo\.gl|t\.co|t\.me|wa\.me|wa\.link)/\S+",
    re.I,
)

SHORTENERS = ("bit.ly", "tinyurl.com", "cutt.ly", "rb.gy", "is.gd", "goo.gl", "t.co")
CHAT_HOSTS = ("t.me", "wa.me", "wa.link", "chat.whatsapp.com", "api.whatsapp.com")
ODD_TLDS = (".xyz", ".top", ".click", ".buzz", ".icu", ".vip")

# Brand -> its real website(s). A link that uses the name on any other site is a lookalike.
BRANDS: dict[str, tuple[str, ...]] = {
    "tcs": ("tcs.com",), "infosys": ("infosys.com",), "wipro": ("wipro.com",),
    "amazon": ("amazon.com", "amazon.in", "amazon.jobs"), "google": ("google.com",),
    "microsoft": ("microsoft.com",), "flipkart": ("flipkart.com",),
    "accenture": ("accenture.com",), "cognizant": ("cognizant.com",),
    "hcl": ("hcltech.com", "hcl.com"), "capgemini": ("capgemini.com",),
    "deloitte": ("deloitte.com",), "ibm": ("ibm.com",), "zoho": ("zoho.com", "zohocorp.com"),
    "paytm": ("paytm.com",), "swiggy": ("swiggy.com",), "zomato": ("zomato.com",),
    "byjus": ("byjus.com",), "upgrad": ("upgrad.com",), "meesho": ("meesho.com",),
}  # fmt: skip
SHORT_BRANDS = {"tcs", "hcl", "ibm"}  # too short to match inside longer words


_NEGATED = re.compile(r"\b(no|zero|nil|without|never|not|free\s+of)\b[^.\n]{0,15}$", re.I)


def _asks_for_money(text: str) -> bool:
    """A fee is only a red flag when it's being asked for: "No registration fee" is the
    opposite, and honest listings say it."""
    for m in _FEE.finditer(text):
        if not _NEGATED.search(text[max(0, m.start() - 25) : m.start()]):
            return True
    return False


def _hosts(text: str) -> list[str]:
    hosts = []
    for raw in _URL.findall(text):
        url = raw.rstrip(".,;")
        parsed = urlsplit(url if "//" in url else f"//{url}")
        if parsed.hostname:
            hosts.append(parsed.hostname.lower())
    return hosts


def _lookalike(host: str) -> str | None:
    labels = re.split(r"[.\-_]", host)
    for brand, real in BRANDS.items():
        if any(host == d or host.endswith(f".{d}") for d in real):
            continue
        for label in labels:
            if label == brand or (brand not in SHORT_BRANDS and label.startswith(brand)):
                return brand
    return None


def _monthly_amounts(text: str) -> list[float]:
    amounts = []
    for m in _MONTHLY.finditer(text):
        raw = m.group(1) or m.group(3)
        value = float(raw.replace(",", ""))
        suffix = (m.group(2) or "").lower()
        value *= 1000 if suffix == "k" else 100_000 if suffix in ("l", "lakh", "lakhs") else 1
        amounts.append(value)
    return amounts


NEXT_STEPS = [
    "Don't pay anything and don't share OTPs, bank details or ID documents. Genuine employers "
    "don't charge candidates.",
    "Open the company's own website by typing its address yourself, not from a link you were "
    "sent, and look for this role on its careers page.",
    "Ask for the offer on the company's own email address, and call a phone number you found on "
    "its official site.",
    "If you already paid or shared details: tell your bank at once, call 1930 (the national "
    "cybercrime helpline) and report at cybercrime.gov.in.",
]


def check_offer(text: str) -> CheckResult:
    text = text.strip()[:MAX_CHARS]
    if len(text) < MIN_CHARS:
        return CheckResult(
            "too_short",
            "Paste more of the message or listing, so there's enough to check.",
            [],
            [],
        )
    found: dict[str, Finding] = {}

    def add(id_: str, level: Level, title: str, why: str) -> None:
        found.setdefault(id_, Finding(id_, level, title, why))

    flags = flags_for(description=text, apply_url="", stipend_min=None, job_type="")
    asks_money = _asks_for_money(text)
    if asks_money:
        add("fee", "high", "It asks you to pay",
            "Real internships and jobs pay you. A fee for registration, a kit, a certificate, "
            "training or 'security' is the most common way students are cheated.")  # fmt: skip
    if _UPI.search(text):
        add(
            "upi",
            "high",
            "It wants money by UPI or QR code",
            "Companies don't collect job-related payments into personal UPI IDs or QR codes.",
        )
    if _SECRETS.search(text):
        add(
            "secrets",
            "high",
            "It asks for an OTP, PIN or password",
            "Nobody who is hiring you needs these. Sharing one can empty your bank account.",
        )
    if _TASKS.search(text):
        add("tasks", "high", "It pays for simple 'tasks'",
            "Liking, rating or completing tasks for money is a known scam that asks for a "
            "deposit after the first small payment.")  # fmt: skip
    if _DOCUMENTS.search(text):
        add("documents", "medium", "It asks for Aadhaar, PAN or bank details up front",
            "A real employer asks for these after you've accepted an offer, and through a formal "
            "process, not in the first message.")  # fmt: skip
    if _NO_INTERVIEW.search(text):
        add(
            "no_interview",
            "medium",
            "It promises a job without an interview",
            "Selection with no interview, or a guaranteed job, is how fake offers hook people.",
        )
    if _EASY_MONEY.search(text):
        add(
            "easy_money",
            "medium",
            "It promises easy money",
            "Large daily earnings with no skills needed doesn't match how real work pays.",
        )
    if "mlm" in flags:
        add(
            "mlm",
            "medium",
            "It looks like network marketing",
            "'Refer and earn' and multi-level schemes pay for recruiting people, not for work.",
        )
    elif "commission_only" in flags:
        add(
            "commission",
            "low",
            "The pay may depend on commission",
            "Fine for some sales roles, but check that there is a fixed stipend or salary.",
        )
    if _GOVERNMENT.search(text) and (asks_money or re.search(r"\bregistration\b", text, re.I)):
        add("government", "medium", "It uses a government name while asking for money",
            "Official bodies such as AICTE don't take payments through personal accounts or "
            "forms like this. Scammers copy their names.")  # fmt: skip
    if _STUDENT_ROLE.search(text) and any(a >= 100_000 for a in _monthly_amounts(text)):
        add("pay", "medium", "The pay is far above normal for an intern",
            "Stipends over ₹1 lakh a month for interns or freshers are very rare. Offers like "
            "this are often bait.")  # fmt: skip
    for domain in _EMAIL.findall(text):
        if any(domain.lower().startswith(m) for m in FREE_MAIL):
            add("free_mail", "medium", "The recruiter writes from a free email address",
                f"Real companies use their own domain, not {domain}. Anyone can open a free "
                "address and use a company's name.")  # fmt: skip
            break
    for host in _hosts(text):
        brand = _lookalike(host)
        if brand:
            add("lookalike", "medium", f"A link looks like {brand.title()} but isn't",
                f"{host} isn't {brand.title()}'s website. Copying a famous name into a web "
                "address is a common trick.")  # fmt: skip
        if host in SHORTENERS:
            add(
                "shortener",
                "medium",
                "A shortened link hides where it goes",
                "You can't tell where it leads until you've opened it.",
            )
        if host in CHAT_HOSTS or "messaging_only" in flags:
            add(
                "chat_only",
                "medium",
                "It moves you to WhatsApp or Telegram",
                "Many scams run entirely in chat, where there's no company page to check.",
            )
        if host.endswith(ODD_TLDS):
            add(
                "odd_site",
                "low",
                "A link ends in an unusual web address type",
                "Cheap endings such as .xyz or .top are used by many throwaway sites.",
            )
    if "messaging_only" in flags:
        add(
            "chat_only",
            "medium",
            "It moves you to WhatsApp or Telegram",
            "Many scams run entirely in chat, where there's no company page to check.",
        )
    if _URGENT.search(text):
        add(
            "urgent",
            "low",
            "It pushes you to hurry",
            "Pressure to act within hours leaves no time to check.",
        )

    findings = sorted(found.values(), key=lambda f: {"high": 0, "medium": 1, "low": 2}[f.level])
    if any(f.level == "high" for f in findings):
        verdict: Verdict = "risky"
        headline = "This matches a known scam pattern. Don't pay or share anything."
    elif any(f.level == "medium" for f in findings):
        verdict = "concerns"
        headline = "Some things here don't look right. Check before you reply."
    else:
        verdict = "none"
        headline = (
            "No red flags found in this text. That doesn't prove it's real, so check "
            "the company yourself."
        )
    return CheckResult(verdict, headline, findings, NEXT_STEPS)
