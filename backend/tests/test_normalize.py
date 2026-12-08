import pytest

from app.sources.normalize import (
    apply_kind_for,
    city_of,
    detect_workplace,
    infer_job_type,
    normalize_company,
    normalize_role,
    normalize_url,
    parse_duration_months,
    parse_stipend,
    stipend_from_text,
)
from app.sources.robots import RobotsPolicy
from app.sources.scam import flags_for
from tests.sources_helpers import INTERNSHALA_ROBOTS


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("₹ 8,000 - 12,500 /month", (8000, 12500)),
        ("₹ 10,000 /month", (10000, 10000)),
        ("Unpaid", (0, 0)),
        ("₹ 5,000 - 18,000 lump sum", (None, None)),
        ("Competative", (None, None)),
        ("$3.5k–$5k/month", (None, None)),  # not INR: unknown rather than wrong
        ("Rs 10k-15k per month", (10000, 15000)),
        ("₹ 6-8 LPA", (50000, 66666)),
        ("₹ 2,00,000 /year", (16666, 16666)),
        ("", (None, None)),
    ],
)
def test_parse_stipend(text: str, expected: tuple[int | None, int | None]) -> None:
    assert parse_stipend(text) == expected


def test_role_and_company_normalization() -> None:
    assert normalize_role("Software Engineer Intern (Backend)") == normalize_role(
        "Backend Software Engineer - Internship"
    )
    assert normalize_role("SDE Intern 2026 (Remote)") == normalize_role("Intern, SDE")
    assert normalize_role("Senior Backend Engineer") != normalize_role("Backend Engineer")
    assert normalize_company("Razorpay Software Private Limited") == normalize_company("Razorpay")
    assert normalize_company("Example Corp Pvt. Ltd.") == "example"


def test_location_and_type() -> None:
    assert city_of("Bengaluru, Karnataka, India", "onsite") == "bangalore"
    assert city_of("Gurugram", "hybrid") == "gurgaon"
    assert city_of("Anywhere", "remote") == "remote"
    assert detect_workplace("Work from home") == "remote"
    assert detect_workplace("Pune (Hybrid)") == "hybrid"
    assert infer_job_type("Data Science Intern") == "internship"
    assert infer_job_type("Analyst", "Internship") == "internship"
    assert infer_job_type("Analyst", "part time") == "part_time"
    assert infer_job_type("Internal Tools Engineer") == "full_time"
    assert infer_job_type("Praktikum im Vertrieb") == "internship"
    assert infer_job_type("Working Student - Paralegal") == "internship"
    assert parse_duration_months("6 Months") == 6
    assert parse_duration_months("8 Weeks") == 2


def test_apply_kind_and_url() -> None:
    assert apply_kind_for("mailto:hr@x.com") == "email"
    assert apply_kind_for("https://jobs.lever.co/x/1/apply") == "ats_form"
    assert apply_kind_for("https://internshala.com/internship/detail/x") == "portal"
    assert apply_kind_for("https://example.com/careers") == "external"
    clean = normalize_url("https://www.Example.com/jobs/1/?utm_source=x#top")
    assert clean == "https://example.com/jobs/1"
    # Identifying parameters are kept: these are two different Greenhouse jobs.
    a = normalize_url("https://stripe.com/jobs/search?gh_jid=1&gh_src=abc")
    b = normalize_url("https://stripe.com/jobs/search?gh_jid=2")
    assert a == "https://stripe.com/jobs/search?gh_jid=1" and a != b


def test_scam_flags() -> None:
    flags = flags_for(
        description="Registration fee of Rs 500 required. Contact us on Telegram.",
        apply_url="mailto:hr.jobs@gmail.com",
        stipend_min=0,
        job_type="internship",
    )
    assert set(flags) == {"fee_required", "messaging_only", "free_email_recruiter", "unpaid"}
    clean = flags_for(
        description="Build APIs", apply_url="https://jobs.lever.co/a", stipend_min=20000,
        job_type="internship",
    )  # fmt: skip
    assert clean == []


def test_robots_wildcards() -> None:
    policy = RobotsPolicy(INTERNSHALA_ROBOTS)
    bot = "FindInternBot/0.1"
    assert policy.allowed(bot, "/internships/computer-science-internship/")
    assert not policy.allowed(bot, "/internships/?page=2")
    assert not policy.allowed(bot, "/internship/details/abc")
    assert not policy.allowed(bot, "/student/dashboard")
    assert not policy.allowed("GPTBot", "/internships/")
    tie = RobotsPolicy("User-agent: *\nDisallow: /a\nAllow: /a\nDisallow: /b$\n")
    assert tie.allowed(bot, "/a/x") and not tie.allowed(bot, "/b") and tie.allowed(bot, "/bc")
    assert RobotsPolicy("").allowed(bot, "/anything")


def test_stipend_from_description() -> None:
    assert stipend_from_text("Pay and perks:\n- Monthly stipend of ₹25,000.") == (25000, 25000)
    assert stipend_from_text("Stipend: Rs. 15,000 - 20,000 per month") == (15000, 20000)
    assert stipend_from_text("CTC: ₹ 6,00,000 per annum") == (50000, 50000)
    assert stipend_from_text("We pay well. Founded in 2015 with 500 people.") == (None, None)
