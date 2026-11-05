"""The resume-versus-job report: honest advice, and no account needed."""

from httpx import AsyncClient

from app.services.matching.report import build_report

JOB = (
    "Backend Developer Intern. You will build REST APIs with Python and FastAPI, store data in "
    "PostgreSQL, deploy with Docker and write tests with Pytest. Kubernetes is a plus."
)
RESUME = """Asha Verma  asha@example.com  +91 98765 43210
EDUCATION
B.Tech Computer Science, 2022 - 2026, CGPA 8.4
PROJECTS
Campus Connect | React, Node.js
- Real-time chat for 500+ students using WebSockets
- Cut page load time by 40% with caching
- Wrote 120 tests for the API
- Served 2000 daily users
SKILLS
Python, FastAPI, PostgreSQL, Git, React
CERTIFICATIONS
AWS Certified Cloud Practitioner, 2025
ACHIEVEMENTS
- Winner of a college hackathon, building a campus app with 3 teammates
"""


def test_matched_and_missing_terms() -> None:
    report = build_report(JOB, RESUME)
    assert {"Python", "FastAPI", "PostgreSQL"} <= set(report.matched)
    assert {"Docker", "Pytest", "Kubernetes"} <= set(report.missing)
    assert report.coverage == round(100 * len(report.matched) / len(report.job_terms))
    assert report.resume_notes == []  # contact, headings and numbers are all there


def test_advice_never_tells_you_to_add_skills_you_lack() -> None:
    advice = " ".join(build_report(JOB, RESUME).advice)
    assert "don't add it" in advice and "really used" in advice
    assert "Docker" in advice  # named so you can check whether you have used it


def test_a_listing_with_no_known_technologies_says_so() -> None:
    report = build_report("Help our team with customer support and social media.", RESUME)
    assert report.coverage is None and report.missing == []
    assert "nothing to compare" in " ".join(report.advice)


def test_readability_notes() -> None:
    notes = " ".join(
        build_report(JOB, "I like computers and I have worked hard on things.").resume_notes
    )
    assert "email or phone" in notes and "heading" in notes and "very short" in notes
    bullets = "\n".join(f"- Did task number {'x' * i} for the team" for i in range(5))
    text = (
        f"Asha asha@example.com\nEDUCATION\nB.Tech\nPROJECTS\n{bullets}\nSKILLS\nPython\n"
        + "x" * 400
    )
    assert "number" in " ".join(build_report(JOB, text).resume_notes)


async def test_public_endpoint(client: AsyncClient) -> None:
    resp = await client.post("/api/tools/match", json={"job": JOB, "resume": RESUME})
    assert resp.status_code == 200
    body = resp.json()
    assert "Python" in body["matched"] and "Docker" in body["missing"]
    assert (
        await client.post("/api/tools/match", json={"job": "", "resume": RESUME})
    ).status_code == 422


async def test_endpoint_is_rate_limited(client: AsyncClient) -> None:
    for _ in range(30):
        assert (
            await client.post("/api/tools/match", json={"job": JOB, "resume": RESUME})
        ).status_code == 200
    assert (
        await client.post("/api/tools/match", json={"job": JOB, "resume": RESUME})
    ).status_code == 429
