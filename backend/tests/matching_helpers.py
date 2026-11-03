from typing import Any

from app.models import Job
from app.schemas.profile import Bullet, Education, Experience, ProfileFacts, Project
from app.sources.normalize import normalize_company, normalize_role


def make_job(**kw: Any) -> Job:
    defaults: dict[str, Any] = {
        "source": "internshala", "external_id": "1", "url": "https://example.com/j/1",
        "apply_url": "https://example.com/j/1", "apply_kind": "external",
        "company": "Acme Labs", "role": "Backend Developer Intern", "location": "Bengaluru",
        "city": "bangalore", "workplace": "onsite", "job_type": "internship",
        "stipend_text": "", "stipend_min": 15000, "stipend_max": 20000, "duration_months": 6,
        "skills": ["Python", "FastAPI"], "description": "Build REST APIs with Python and SQL.",
        "flags": [], "status": "open", "canonical_key": "k", "raw": {},
    }  # fmt: skip
    defaults.update(kw)
    defaults.setdefault("company_norm", normalize_company(defaults["company"]))
    defaults.setdefault("role_norm", normalize_role(defaults["role"]))
    return Job(**defaults)


FACTS = ProfileFacts(
    summary="Final-year CS student who builds backend services.",
    skills=["Python", "FastAPI", "PostgreSQL", "React", "Git"],
    experience=[
        Experience(
            id="exp_1", company="Acme Labs", title="Backend Intern", start="May 2025",
            end="Jul 2025",
            bullets=[
                Bullet(id="b_1", text="Built REST APIs with FastAPI and PostgreSQL serving 2k daily users"),
                Bullet(id="b_2", text="Wrote unit tests that cut production bugs"),
            ],
        )
    ],
    projects=[
        Project(id="prj_1", name="Campus Connect", tech=["React", "Node.js", "MongoDB"],
                bullets=[Bullet(id="b_3", text="Real-time chat for 500+ students using WebSockets")]),
        Project(id="prj_2", name="Expense Bot", tech=["Python"],
                bullets=[Bullet(id="b_4", text="Telegram bot that tracks shared expenses")]),
    ],
    education=[Education(id="edu_1", institution="Example Institute of Technology",
                         degree="B.Tech", field="Computer Science", end="2026", grade="CGPA 8.6")],
)  # fmt: skip
