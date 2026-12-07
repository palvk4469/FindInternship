"""'Try it': a resume or LinkedIn PDF in, matching internships out, nothing stored."""

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.config import get_settings
from app.db import SessionLocal
from app.models import Preferences, Profile, Resume, User
from app.services.mail import MemoryTransport
from tests.conftest import make_pdf, signup_verified
from tests.matching_helpers import make_job

RESUME_LINES = [
    "Asha Verma",
    "asha.verma@example.com | github.com/ashaverma",
    "EDUCATION",
    "Example Institute of Technology",
    "B.Tech Computer Science, 2022 - 2026, CGPA 8.6",
    "PROJECTS",
    "Campus Connect | React, Node.js",
    "- Real-time chat for 500+ students",
    "SKILLS",
    "Python, FastAPI, SQL, React, Git, Docker",
]
# A LinkedIn "Save to PDF" export reads much like this.
LINKEDIN_LINES = [
    "Ravi Kumar",
    "Frontend developer | B.Tech CSE",
    "www.linkedin.com/in/ravikumar-dev (LinkedIn)",
    "SKILLS",
    "React, TypeScript, Next.js, CSS, Git",
    "EDUCATION",
    "Example University",
    "B.Tech Computer Science, 2023 - 2027",
]


async def seed() -> None:
    now = datetime.now(UTC)
    async with SessionLocal() as s:
        s.add(make_job(external_id="1", url="https://example.com/1", first_seen=now))
        s.add(make_job(external_id="2", url="https://example.com/2", company="Pixel Co",
                       role="Frontend Developer Intern", skills=["React", "TypeScript"],
                       description="Build UI with React, TypeScript and Next.js.",
                       first_seen=now))  # fmt: skip
        s.add(make_job(external_id="3", url="https://example.com/3", company="Closed Co",
                       status="closed", first_seen=now))  # fmt: skip
        s.add(make_job(external_id="4", url="https://example.com/4", company="Fee Co",
                       flags=["fee_required"], first_seen=now))  # fmt: skip
        s.add(make_job(external_id="5", url="https://example.com/5", company="Strict Co",
                       description="Python and FastAPI. Only for the 2024 batch.",
                       first_seen=now))  # fmt: skip
        await s.commit()


async def counts() -> tuple[int, int, int, int]:
    async with SessionLocal() as s:
        return tuple(  # type: ignore[return-value]
            [await s.scalar(select(func.count()).select_from(m)) or 0
             for m in (User, Profile, Resume, Preferences)]
        )  # fmt: skip


async def test_resume_pdf_gives_explained_matches(client: AsyncClient) -> None:
    await seed()
    before = await counts()
    resp = await client.post("/api/public/try", files={"file": ("r.pdf", make_pdf(RESUME_LINES))})
    assert resp.status_code == 200, resp.text
    out = resp.json()
    companies = [m["job"]["company"] for m in out["matches"]]
    assert companies[0] == "Acme Labs"
    assert "Closed Co" not in companies and "Fee Co" not in companies
    assert "Strict Co" not in companies  # the 2026 batch isn't eligible
    top = out["matches"][0]
    assert top["strengths"] and top["score"] >= 30
    assert out["extraction"]["contact"]["full_name"] == "Asha Verma"
    assert out["graduation_year"] == 2026 and out["scanned"] == 4
    assert await counts() == before  # nothing stored


async def test_linkedin_text_and_preferences(client: AsyncClient) -> None:
    await seed()
    resp = await client.post(
        "/api/public/try",
        data={"text": "\n".join(LINKEDIN_LINES), "roles": "Frontend Developer Intern",
              "linkedin": "https://www.linkedin.com/in/ravikumar-dev"},
    )  # fmt: skip
    assert resp.status_code == 200, resp.text
    out = resp.json()
    assert out["matches"][0]["job"]["company"] == "Pixel Co"
    assert out["roles"] == ["Frontend Developer Intern"]
    assert "linkedin.com/in/ravikumar-dev" in out["extraction"]["contact"]["links"]["linkedin"]
    assert any("project" in t.lower() for t in out["tips"])


async def test_bad_input(client: AsyncClient) -> None:
    assert (await client.post("/api/public/try", data={})).status_code == 422
    bad = await client.post("/api/public/try",
                            data={"text": "x", "linkedin": "https://evil.example/in/x"})  # fmt: skip
    assert bad.status_code == 422 and "LinkedIn" in bad.json()["detail"]
    scan = await client.post("/api/public/try", files={"file": ("r.pdf", make_pdf(["Hi"]))})
    assert scan.status_code == 422 and "scan" in scan.json()["detail"]
    notpdf = await client.post("/api/public/try", files={"file": ("r.pdf", b"hello")})
    assert notpdf.status_code == 422


async def test_rate_limited(client: AsyncClient) -> None:
    for _ in range(10):
        await client.post("/api/public/try", data={"text": "Skills: Python"})
    assert (await client.post("/api/public/try", data={"text": "x"})).status_code == 429


async def test_off_when_public_jobs_disabled(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "public_jobs", False)
    assert (await client.post("/api/public/try", data={"text": "x"})).status_code == 404


async def test_import_after_signup(
    client: AsyncClient, outbox: MemoryTransport, enqueued: list[tuple[str, tuple[object, ...]]]
) -> None:
    out = (
        await client.post("/api/public/try", files={"file": ("r.pdf", make_pdf(RESUME_LINES))})
    ).json()
    assert (await client.post("/api/resumes/import", json=out["extraction"])).status_code == 401
    await signup_verified(client, outbox, "a@example.com")
    resp = await client.post("/api/resumes/import", json=out["extraction"])
    assert resp.status_code == 200, resp.text
    profile = resp.json()
    assert profile["full_name"] == "Asha Verma" and profile["facts_confirmed_at"] is None
    assert "Python" in profile["facts"]["skills"]
    prefs = (await client.get("/api/preferences")).json()
    assert prefs["graduation_year"] == 2026 and prefs["roles"]
    assert [name for name, _ in enqueued] == ["match_user"]
