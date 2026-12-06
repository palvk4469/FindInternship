"""How likely a cold email is to be read and answered. Rules, with a note for each problem.

Founders and hiring managers get many near-identical student emails ("Respected Sir/Ma'am, I am
writing to express my interest…"). What gets answers: short, specific to the company, one
concrete result, and one clear, small ask.
"""

import re
from dataclasses import dataclass, field

BLOCK_BELOW = 40  # sending a draft scoring lower needs the student to insist

_CLICHES = [
    "esteemed organization", "esteemed organisation", "respected sir", "sir/ma'am",
    "sir/madam", "dear sir", "to whom it may concern", "i hope this email finds you well",
    "i hope this mail finds you well", "i am writing to express my interest", "kindly",
    "do the needful", "hardworking", "hard-working", "quick learner", "passionate about",
    "seeking an opportunity", "golden opportunity", "please find attached my resume",
]  # fmt: skip
_SPAM = re.compile(r"\b(urgent|guaranteed|100%|free|act now|limited time)\b", re.I)
_ASK = re.compile(r"\?|\b(chat|call|talk|consider|interview|open to|happy to|would you)\b", re.I)
_NUMBER = re.compile(r"\d")
_LINK = re.compile(r"https?://")
_GENERIC_SUBJECT = re.compile(r"^(job|internship|application|request|resume|cv|hello|hi)\b", re.I)


@dataclass
class Quality:
    score: int
    notes: list[str] = field(default_factory=list)


def check(subject: str, body: str, company: str) -> Quality:
    notes: list[str] = []
    score = 100
    low = body.lower()

    found = [c for c in _CLICHES if c in low]
    if found:
        score -= min(45, 15 * len(found))
        notes.append(f"Cut the stock phrases ({', '.join(found[:3])}): founders skip emails that "
                     "open like every other one.")  # fmt: skip
    words = len(body.split())
    if words < 60:
        score -= 15
        notes.append("Too short to say why you: add one concrete thing you built.")
    elif words > 250:
        score -= 35
        notes.append(f"{words} words is long for a first email: aim for 90–150.")
    elif words > 180:
        score -= 20
        notes.append(f"{words} words: trim to about 150 so it's read on a phone.")
    if company and company.lower() not in low:
        score -= 15
        notes.append(f"Mention {company} by name and why them, so it doesn't read as a mass email.")
    if not _NUMBER.search(body):
        score -= 10
        notes.append("Add one result with a number (users, speed-up, accuracy, rank).")
    if not _ASK.search(body):
        score -= 15
        notes.append("End with one small, clear ask, like a 15-minute call or being considered "
                     "for an internship.")  # fmt: skip
    if _SPAM.search(body) or sum(1 for w in body.split() if len(w) > 3 and w.isupper()) > 2:
        score -= 10
        notes.append("Avoid words and capitals that look like spam.")
    if body.count("!") > 2:
        score -= 5
        notes.append("Use fewer exclamation marks.")
    if len(_LINK.findall(body)) > 3:
        score -= 10
        notes.append("Keep it to two or three links: more look like spam.")
    subject = subject.strip()
    if not subject:
        score -= 20
        notes.append("Add a subject line.")
    else:
        if len(subject) > 70:
            score -= 10
            notes.append("Shorten the subject to under 70 characters.")
        if _GENERIC_SUBJECT.match(subject) and company.lower() not in subject.lower():
            score -= 10
            notes.append("Make the subject specific (the role, the company, or what you built).")
    return Quality(max(0, min(100, score)), notes)
