from app.models import Resume
from app.schemas.preferences import PreferencesData
from app.services.matching.filters import hard_filter
from app.services.matching.keywords import keyword_score, role_similarity
from tests.matching_helpers import FACTS, make_job

PREFS = PreferencesData(roles=["Backend Intern"], graduation_year=2026, paid_only=True)


def test_hard_filters() -> None:
    assert hard_filter(make_job(), PREFS) is None
    cases = {
        "job_type": make_job(job_type="full_time"),
        "risky": make_job(flags=["fee_required"]),
        "remote_region": make_job(workplace="remote", location="Remote - US"),
        "location": make_job(location="San Francisco, CA"),
        "unpaid": make_job(stipend_min=0, stipend_max=0),
        "batch": make_job(description="Open only to 2024 and 2025 batch students."),
        "excluded_company": make_job(company="Spammy Pvt Ltd"),
        "excluded_keyword": make_job(description="Telecalling and cold calls."),
        "stipend": make_job(stipend_min=2000, stipend_max=4000),
        "duration": make_job(duration_months=12),
    }
    prefs = PREFS.model_copy(
        update={"excluded_companies": ["Spammy"], "excluded_keywords": ["telecalling"],
                "min_stipend": 5000, "max_duration_months": 6}
    )  # fmt: skip
    for reason, job in cases.items():
        assert hard_filter(job, prefs) == reason, reason
    # Remote India / worldwide jobs are fine; unknown pay is not filtered out.
    assert hard_filter(make_job(workplace="remote", location="Remote, India"), prefs) is None
    assert hard_filter(make_job(stipend_min=None, stipend_max=None), prefs) is None
    # Preferred cities restrict on-site jobs only.
    city_prefs = PREFS.model_copy(update={"locations": ["Pune"]})
    assert hard_filter(make_job(location="Bengaluru"), city_prefs) == "location"
    assert hard_filter(make_job(workplace="remote", location="Remote"), city_prefs) is None


def test_full_time_jobs_needing_experience_are_left_out() -> None:
    prefs = PREFS.model_copy(update={"job_types": ["internship", "full_time"]})
    senior = make_job(job_type="full_time", role="Senior Backend Engineer")
    experienced = make_job(job_type="full_time", role="Backend Engineer",
                           description="3+ years of experience with Python required.")  # fmt: skip
    fresher = make_job(job_type="full_time", role="Graduate Engineer Trainee",
                       description="0-1 years of experience.")  # fmt: skip
    assert hard_filter(senior, prefs) == "experience"
    assert hard_filter(experienced, prefs) == "experience"
    assert hard_filter(fresher, prefs) is None


def test_keyword_score_and_resume_choice() -> None:
    backend = Resume(label="Backend", tags=["backend"], text="Python FastAPI PostgreSQL APIs")
    frontend = Resume(label="Frontend", tags=["frontend"], text="React TypeScript CSS")
    good = keyword_score(make_job(), FACTS, PREFS, [frontend, backend])
    poor = keyword_score(
        make_job(role="Graphic Design Intern", skills=["Photoshop"], description="Design posters."),
        FACTS, PREFS, [frontend, backend],
    )  # fmt: skip
    assert good.score > poor.score + 30
    assert "Python" in good.matched and good.resume_id == backend.id


def test_role_similarity() -> None:
    assert role_similarity("Backend Intern", "Backend Developer Intern") == 100
    assert role_similarity("Backend Intern", "Marketing Intern") == 0
    assert role_similarity("Data Analyst", "Data Scientist") == 50
    assert role_similarity("SDE Intern", "Software Development Engineer (SDE) Intern") == 100
    assert role_similarity("Machine Learning", "Machine-Learning Engineer") == 100


def test_acronyms_and_plain_english() -> None:
    assert role_similarity("SDE Intern", "Software Development Engineer Intern") == 100
    assert role_similarity("ML Intern", "Machine Learning Intern") == 100
    # "go" in plain English isn't the Go language; a listing without tech is neutral.
    job = make_job(role="Software Development Engineer Intern", skills=[],
                   description="We're ready to go.\nGo deep. Join our team for 6 months.")  # fmt: skip
    prefs = PREFS.model_copy(update={"roles": ["SDE Intern"]})
    result = keyword_score(job, FACTS, prefs, [])
    assert result.missing == [] and result.score >= 70


def test_ambiguous_skill_names() -> None:
    from app.services.resume.extract import mentions_term

    assert mentions_term("Go", "Backend services in Go and Python")
    assert mentions_term("Go", "Skills: Python, Go, SQL")
    assert not mentions_term("Go", "Go deep. Learn the product.")
    assert not mentions_term("Go", "ready to go")
    assert mentions_term("REST", "Design REST APIs")
    assert not mentions_term("REST", "Rest assured, we pay well")


def test_cover_letter_template_grammar() -> None:
    from app.services.resume.tailor import _as_sentence

    assert (
        _as_sentence("In my project X", "Built a chat app.")
        == "In my project X, I built a chat app."
    )
    assert (
        _as_sentence("In my project X", "Real-time chat for 500+ students")
        == "In my project X: real-time chat for 500+ students."
    )


def test_international_students_and_jobs_abroad() -> None:
    def left_out(country: str, location: str, workplace: str = "onsite") -> str | None:
        prefs = PreferencesData(country=country, job_types=["internship"])
        return hard_filter(make_job(location=location, workplace=workplace), prefs)

    # India stays the default and keeps its city list.
    assert left_out("India", "Bengaluru") is None
    assert left_out("India", "San Francisco, CA") == "location"
    # Other countries understand common names and big cities.
    assert left_out("United States", "San Francisco, CA") is None
    assert left_out("United States", "Remote (USA)", "remote") is None
    assert left_out("United Kingdom", "London, England") is None
    assert left_out("United Kingdom", "Bengaluru") == "location"
    # Several countries, and "Anywhere" for students who can relocate.
    assert left_out("India, Singapore", "Singapore") is None
    assert left_out("Anywhere", "Zurich, Switzerland") is None
    assert left_out("Anywhere", "Remote - US only", "remote") is None
    # "us" is a whole word, not part of "Austin" or "business".
    assert left_out("United States", "Business Bay, Dubai") == "location"
