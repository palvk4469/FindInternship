"""Red flags in listings. Flags never hide a job by themselves; matching uses them to skip or
warn, and the student always sees why."""

import re

FREE_MAIL = ("gmail.com", "yahoo.", "outlook.com", "hotmail.", "rediffmail.com", "ymail.com")

_PATTERNS = {
    "fee_required": re.compile(
        r"(registration|security|training|joining|processing|application|kit)\s+(fee|deposit|charges?)"
        r"|refundable deposit|pay\s+(rs\.?|₹|inr)\s*\d",
        re.I,
    ),
    "commission_only": re.compile(r"commission[\s-]*(based|only)|only\s+incentives?", re.I),
    "mlm": re.compile(
        r"network marketing|"
        r"multi[\s-]?level\s+(marketing|network|business|commission|earning|income)"
        r"|refer\s+and\s+earn|chain marketing",
        re.I,
    ),
    "messaging_only": re.compile(
        r"(apply|contact|message)\s+(us\s+)?(on|via)\s+(telegram|whatsapp)", re.I
    ),
}


def flags_for(
    *, description: str, apply_url: str, stipend_min: int | None, job_type: str
) -> list[str]:
    flags = [name for name, pattern in _PATTERNS.items() if pattern.search(description)]
    low = apply_url.lower()
    if low.startswith("mailto:") and any(d in low for d in FREE_MAIL):
        flags.append("free_email_recruiter")
    if "wa.me/" in low or "t.me/" in low or "telegram" in low:
        flags.append("messaging_only")
    if stipend_min == 0 and job_type == "internship":
        flags.append("unpaid")
    if stipend_min and job_type == "internship" and stipend_min > 300_000:
        flags.append("implausible_pay")
    return sorted(set(flags))
