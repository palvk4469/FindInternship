"""How much work it takes a student to apply, judged from the job's apply link alone.

Nothing here fetches a page, so it's a hint: the label says "may need an account", never that
one is certainly required. The SQL version lets the matches list put easy jobs first.
"""

from typing import Literal

from sqlalchemy import ColumnElement, case, or_

from app.models import Job

Effort = Literal["email", "no_account", "internshala_account", "portal_account",
                 "company_account", "unknown"]  # fmt: skip

# Application forms that don't ask the student to create a company account.
NO_ACCOUNT = (
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "workable.com",
    "forms.gle",
    "typeform.com",
    "docs.google.com/forms",
)
PORTALS = ("naukri.com", "linkedin.com")
INTERNSHALA = "internshala.com"

# Lower means less work. Email and no-account forms rank the same.
RANK: dict[str, int] = {
    "email": 0,
    "no_account": 0,
    "internshala_account": 1,
    "portal_account": 2,
    "company_account": 3,
    "unknown": 4,
}


def effort_for(source: str, apply_kind: str, apply_url: str) -> Effort:
    low = apply_url.lower()
    if apply_kind == "email" or low.startswith("mailto:"):
        return "email"
    if any(host in low for host in NO_ACCOUNT):
        return "no_account"
    if source == "internshala" or INTERNSHALA in low:
        return "internshala_account"
    if any(host in low for host in PORTALS):
        return "portal_account"
    if not low:
        return "unknown"
    return "company_account"


def effort_rank(effort: str) -> int:
    return RANK.get(effort, RANK["unknown"])


def effort_rank_sql() -> ColumnElement[int]:
    """The same ranking as `effort_rank(effort_for(...))`, computed by the database."""
    url = Job.apply_url
    return case(
        (or_(Job.apply_kind == "email", url.ilike("mailto:%")), RANK["email"]),
        (or_(*(url.ilike(f"%{h}%") for h in NO_ACCOUNT)), RANK["no_account"]),
        (or_(Job.source == "internshala", url.ilike(f"%{INTERNSHALA}%")),
         RANK["internshala_account"]),
        (or_(*(url.ilike(f"%{h}%") for h in PORTALS)), RANK["portal_account"]),
        (url == "", RANK["unknown"]),
        else_=RANK["company_account"],
    )  # fmt: skip
