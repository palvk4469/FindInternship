"""The ATS check: keyword match, the student's own matching skills added, format checks."""

from app.services.resume.ats import add_matching_skills, ats_report, mentions, wanted_terms
from app.services.resume.tailor import basic_content
from tests.matching_helpers import FACTS, make_job

RESUME = """Asha Verma
+91-90000 00000 | asha@example.com | github.com/asha
Summary
Final-year CS student who builds backend services with Python and FastAPI.
Education
Example Institute of Technology   2026
Experience
Acme Labs
Backend Intern   May 2025 – Jul 2025
• Built REST APIs with FastAPI and PostgreSQL serving 2k daily users
• Wrote unit tests that cut production bugs
Technical Skills
Skills: Python, FastAPI, PostgreSQL, React, Git
"""


def test_spellings_of_the_same_tool_match() -> None:
    assert mentions("React.js", "Built with React") and mentions("ReactJS", "React.js app")
    assert mentions("Node", "Node.js") and not mentions("C", "C++ only")


def test_job_skills_the_student_has_are_added_and_nothing_else() -> None:
    job = make_job(
        role="Full Stack Developer Intern",
        skills=["ReactJS", "Node", "Docker"],
        description="MongoDB and REST APIs.",
    )
    content = basic_content(FACTS, job)
    content.skills = ["Python"]  # as if the AI had left the rest out
    added = add_matching_skills(content, FACTS, job)
    assert added == ["React", "Node.js", "MongoDB"]  # from skills and project tech
    assert content.skills == ["React", "Node.js", "MongoDB", "Python"]
    assert "Docker" not in content.skills  # asked for, but not the student's
    assert add_matching_skills(content, FACTS, job) == []  # nothing twice


def test_report_scores_keywords_title_and_format() -> None:
    job = make_job()  # Backend Developer Intern: Python, FastAPI, SQL, REST
    assert wanted_terms(job) == ["Python", "SQL", "FastAPI", "REST"]
    report = ats_report(RESUME, 1, job, FACTS, added=["FastAPI"])
    assert report.matched == ["Python", "FastAPI", "REST"]
    assert report.missing == ["SQL"]  # not in the facts: to learn, never to add
    # "Backend Developer Intern": the resume says "backend" but never developer or engineer.
    assert report.keyword_score == 75 and report.title_score == 50
    assert all(c.ok for c in report.checks)
    assert report.score == round(0.65 * 75 + 0.15 * 50 + 0.20 * 100)
    developer = ats_report(RESUME.replace("Backend Intern", "Backend Developer"), 1, job, FACTS)
    assert developer.title_score == 100
    assert report.added == ["FastAPI"]


def test_format_problems_are_explained() -> None:
    text = "Asha Verma asha@example.com\nSome text without headings\n• Did things\n• More things"
    report = ats_report(text, 2, make_job(), FACTS)
    failed = {c.label for c in report.checks if not c.ok}
    assert failed == {
        "Email and phone number are readable",
        "Your name is on its own first line",
        "Standard section headings",
        "Fits on one page",
        "Bullets show results with numbers",
    }
    assert all(c.tip for c in report.checks if not c.ok and "first line" not in c.label)


def test_listing_without_known_technologies_scores_on_title_and_format() -> None:
    job = make_job(role="Backend Intern", skills=[], description="Join our team.")
    report = ats_report(RESUME, 1, job, FACTS)
    assert report.keyword_score is None and report.score == 100
