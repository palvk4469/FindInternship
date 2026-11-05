"""The public offer checker: real-looking scams are caught, honest listings aren't flagged."""

import pytest
from httpx import AsyncClient

from app.services.offercheck import check_offer

FEE_OFFER = (
    "Congratulations! You are selected for a Software Intern role at 23,000 per month. "
    "To confirm your enrolment pay ₹1,594 as internship fees through the form link below. "
    "Complete the payment online today."
)
REGISTRATION = (
    "Placement drive in Delhi. Pay registration fee Rs. 6000 to confirm your seat. "
    "Travel at your own cost. 100% placement guaranteed, no interview."
)
TASK_SCAM = (
    "Work from home, no experience needed. Complete simple tasks, like and subscribe to videos "
    "and earn ₹5000 per day. Contact us on Telegram: t.me/jobs_hr_official"
)
LOOKALIKE = (
    "Dear candidate, you are shortlisted for the TCS internship program. Register at "
    "https://tcs-careers-india.xyz/apply and share your Aadhaar and bank details to proceed."
)
HR_GMAIL = (
    "Hi, we are hiring interns for Infosys. Send your resume to hr.infosys.jobs@gmail.com and "
    "pay the security deposit via UPI to hrdesk@ybl. Apply within 24 hours, limited seats."
)
HONEST = (
    "Backend Developer Intern at Acme Labs, Bengaluru. Stipend ₹25,000 per month for 6 months. "
    "You'll build REST APIs with Python and PostgreSQL. Apply on our careers page at "
    "https://acme.com/careers. Selection is through a coding round and two interviews. "
    "There is no registration fee at any stage."
)


def ids(text: str) -> set[str]:
    return {f.id for f in check_offer(text).findings}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (FEE_OFFER, {"fee"}),
        (REGISTRATION, {"fee", "no_interview"}),
        (TASK_SCAM, {"tasks", "easy_money", "chat_only"}),
        (LOOKALIKE, {"lookalike", "documents", "odd_site"}),
        (
            "Hello, you need to pay the amount to our UPI id before the interview starts today.",
            {"upi"},
        ),
        (
            "Please pay ₹500 using PhonePe to confirm your slot for the batch starting Monday.",
            {"upi", "fee"},
        ),
        (HR_GMAIL, {"fee", "upi", "free_mail", "urgent"}),
    ],
)
def test_scams_are_caught(text: str, expected: set[str]) -> None:
    assert expected <= ids(text), ids(text)


@pytest.mark.parametrize("text", [FEE_OFFER, REGISTRATION, TASK_SCAM, HR_GMAIL])
def test_clear_scams_are_called_risky(text: str) -> None:
    assert check_offer(text).verdict == "risky"


def test_a_lookalike_alone_is_a_concern_not_a_certainty() -> None:
    result = check_offer(
        "You are invited to the Wipro campus program. Details at https://wipro-careers.in/apply "
        "where you can read the eligibility and the dates for the aptitude test next month."
    )
    assert result.verdict == "concerns" and ids_of(result) == {"lookalike"}


def ids_of(result) -> set[str]:  # type: ignore[no-untyped-def]
    return {f.id for f in result.findings}


def test_an_honest_listing_has_no_red_flags_and_is_never_called_safe() -> None:
    result = check_offer(HONEST)
    assert result.verdict == "none" and result.findings == []
    assert "safe" not in result.headline.lower()
    assert "check the company yourself" in result.headline


@pytest.mark.parametrize(
    "text",
    [
        "Visit https://www.tcs.com/careers or https://careers.google.com/students to apply for "
        "our internship program for the 2026 batch. Stipend ₹30,000 per month.",
        "Interview process: no application fee, no registration fee, and no security deposit "
        "is ever taken by us. Applications close next month for the data science internship.",
        "Stipend will be paid monthly. Reach us at hr@startup.in for any questions about the "
        "backend internship, which runs for four months from January.",
    ],
)
def test_real_sites_and_negated_fees_are_not_flagged(text: str) -> None:
    assert check_offer(text).findings == [], ids(text)


@pytest.mark.parametrize(
    "text",
    [
        "Build payments products used by millions: UPI collect requests, QR code payments and "
        "autopay mandates. You will work with the payments platform team in Bengaluru.",
        "Our app lets users scan a QR code and pay with UPI, Google Pay or PhonePe at shops.",
        "Complete the assigned tasks in each sprint and review pull requests for the team. "
        "Great mentoring and a stipend of ₹20,000 per month for the engineering internship.",
        "Track cost per task and per resolved request when you lead the technical evaluation of "
        "our AI agents. Read our guide at https://handbook.notion.site/engineering to prepare.",
        "Build, develop and orchestrate multi-level executive relationships for the assigned "
        "portfolio of customers, and measure the cost per task for the support team.",
        "Apply for the backend internship at our Pune office. Compensation includes "
        "commission-based bonuses on top of the fixed monthly stipend.",
    ],
)
def test_listings_that_only_mention_payments_or_tasks_are_not_risky(text: str) -> None:
    assert check_offer(text).verdict == "none", ids(text)


def test_low_notes_alone_do_not_raise_the_verdict() -> None:
    result = check_offer(
        "Urgent hiring for the backend internship. Apply at https://acme.com/careers before "
        "the deadline next week. Stipend ₹20,000 per month with a certificate."
    )
    assert result.verdict == "none" and [f.id for f in result.findings] == ["urgent"]


def test_network_marketing_phrases_are_still_caught() -> None:
    assert "mlm" in ids(
        "Join our multi-level marketing team! Refer and earn unlimited income by adding members "
        "to your network, with no investment needed at all."
    )


def test_unrealistic_intern_pay() -> None:
    assert "pay" in ids(
        "Software internship at a startup, stipend ₹1,50,000 per month, apply by replying."
    )
    assert "pay" not in ids("Senior engineer role, salary ₹1,50,000 per month, apply by email.")


def test_too_little_text() -> None:
    assert check_offer("pay now").verdict == "too_short"


def test_every_result_says_what_to_do() -> None:
    steps = " ".join(check_offer(FEE_OFFER).next_steps)
    assert "1930" in steps and "cybercrime.gov.in" in steps


async def test_public_endpoint_needs_no_login_and_stores_nothing(client: AsyncClient) -> None:
    resp = await client.post("/api/check", json={"text": FEE_OFFER})
    assert resp.status_code == 200
    body = resp.json()
    assert body["verdict"] == "risky" and body["findings"][0]["id"] in {"fee", "upi"}
    assert (await client.post("/api/check", json={"text": ""})).status_code == 422


async def test_endpoint_is_rate_limited(client: AsyncClient) -> None:
    for _ in range(30):
        assert (await client.post("/api/check", json={"text": HONEST})).status_code == 200
    assert (await client.post("/api/check", json={"text": HONEST})).status_code == 429
