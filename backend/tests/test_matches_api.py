import io
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from pydantic import BaseModel
from pypdf import PdfReader
from sqlalchemy import select

import app.api.matches
import app.workers.main
from app.db import SessionLocal
from app.models import Job, Match, User
from app.schemas.matching import MatchAssessment
from app.schemas.tailoring import TailoredBullet, TailoredContent, TailoredItem, TailorOutput
from app.services.llm import LLMError
from app.services.mail import MemoryTransport
from app.services.matching.engine import run_matching
from tests.conftest import signup_verified
from tests.matching_helpers import FACTS, make_job

PREFS = {"roles": ["Backend Intern"], "job_types": ["internship"], "graduation_year": 2026}


async def seed(*jobs: Job) -> None:
    async with SessionLocal() as s:
        for i, job in enumerate(jobs):
            job.external_id = job.external_id if job.external_id != "1" else f"j{i}"
            job.canonical_key = f"k{i}"
            job.posted_at = datetime.now(UTC)
            s.add(job)
        await s.commit()


async def setup_student(client: AsyncClient, confirm: bool = True) -> User:
    await client.put("/api/profile", json={"full_name": "Asha Verma", "phone": "+91 98765 43210"})
    await client.put("/api/profile/facts", json={"facts": FACTS.model_dump(), "confirm": confirm})
    await client.put("/api/preferences", json=PREFS)
    async with SessionLocal() as s:
        user = await s.scalar(select(User))
        assert user is not None
        return user


async def match(user: User, llm: object = None) -> None:
    async with SessionLocal() as s:
        db_user = await s.get(User, user.id)
        assert db_user is not None
        await run_matching(s, db_user, llm)  # type: ignore[arg-type]


def jobs() -> tuple[Job, ...]:
    return (
        make_job(role="Backend Developer Intern"),
        make_job(role="Frontend Intern", skills=["React"], description="React and CSS."),
        make_job(role="Marketing Intern", skills=["SEO"], description="Social media posts."),
        make_job(role="Backend Intern", location="Remote - US", workplace="remote"),
        make_job(role="Data Intern", description="For 2024 batch only."),
    )


async def test_matching_and_status(user_client: AsyncClient, enqueued: list) -> None:
    user = await setup_student(user_client)
    assert ("match_user", (str(user.id),)) in enqueued  # saving preferences triggers matching
    await seed(*jobs())
    await match(user)

    status = (await user_client.get("/api/matches/status")).json()
    assert status["last_run"]["filtered"] == {"remote_region": 1, "batch": 1}
    assert status["last_run"]["passed"] == 3 and status["facts_confirmed"] is True

    page = (await user_client.get("/api/matches", params={"min_score": 0})).json()
    roles = [m["job"]["role"] for m in page["items"]]
    assert roles[0] == "Backend Developer Intern" and set(roles) == {
        "Backend Developer Intern", "Frontend Intern", "Marketing Intern"
    }  # fmt: skip
    top = page["items"][0]
    assert top["method"] == "keyword" and "Python" in top["reasons"]["matched_skills"]

    # Default listing hides matches below the student's threshold (65), and keyword-only
    # matches below the lower keyword cut-off (46).
    default = (await user_client.get("/api/matches")).json()
    assert all(m["score"] >= (46 if m["method"] == "keyword" else 65) for m in default["items"])

    # Shortlisted matches survive a preference change that would filter them out.
    await user_client.patch(f"/api/matches/{top['id']}", json={"decision": "shortlisted"})
    await user_client.put("/api/preferences", json={**PREFS, "excluded_companies": ["Acme Labs"]})
    await match(user)
    shortlisted = (await user_client.get("/api/matches", params={"decision": "shortlisted"})).json()
    assert [m["id"] for m in shortlisted["items"]] == [top["id"]]
    assert (await user_client.get("/api/matches", params={"min_score": 0})).json()["total"] == 0


class FakeLLM:
    name = "fake"
    model = "fake-1"

    def __init__(self, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        self.calls += 1
        if self.fail:
            raise LLMError("quota exceeded")
        if schema is MatchAssessment:
            eligible = "MBA" not in prompt
            return schema.model_validate(
                {"score": 90, "summary": "You fit.", "strengths": ["FastAPI APIs"],
                 "gaps": ["No Docker"], "eligible": eligible,
                 "eligibility_note": "" if eligible else "Needs an MBA", "best_resume_index": -1}
            )  # fmt: skip
        assert schema is TailorOutput
        content = TailoredContent(
            summary="Backend-focused CS student.",
            skills=["FastAPI", "Python", "Docker"],  # Docker is invented
            experience=[TailoredItem(source_id="exp_1", bullets=[
                TailoredBullet(source_id="b_1", text="Shipped FastAPI + PostgreSQL REST APIs for 2k daily users"),
            ])],
            projects=[TailoredItem(source_id="prj_2", bullets=[
                TailoredBullet(source_id="b_4", text="Telegram bot tracking shared expenses for 300 users"),
            ])],
        )  # fmt: skip
        return schema.model_validate(
            {"content": content.model_dump(), "cover_letter_paragraphs": [
                "I'd love to join Acme Labs as a Backend Developer Intern.",
                "At Acme Labs I built REST APIs with FastAPI and PostgreSQL.",
                "I'm keen to learn Docker and grow with the team.",
            ]}
        )  # fmt: skip


async def test_llm_scoring(user_client: AsyncClient) -> None:
    user = await setup_student(user_client)
    mba = make_job(role="Backend Platform Intern", external_id="mba",
                   description="Python and FastAPI APIs. Only MBA students may apply.")  # fmt: skip
    await seed(*jobs(), mba)
    llm = FakeLLM()
    await match(user, llm)
    page = (await user_client.get("/api/matches", params={"min_score": 0})).json()
    by_role = {m["job"]["role"]: m for m in page["items"]}
    backend = by_role["Backend Developer Intern"]
    assert backend["method"] == "llm:fake" and backend["score"] == 90
    assert backend["reasons"]["gaps"] == ["No Docker"]
    # Not eligible: capped at 30 with the reason shown.
    ineligible = by_role["Backend Platform Intern"]
    assert ineligible["score"] == 30 and "Needs an MBA" in ineligible["reasons"]["warnings"]
    # Keyword scores this low aren't worth an LLM call.
    assert by_role["Marketing Intern"]["method"] == "keyword"
    assert by_role["Frontend Intern"]["method"] == "keyword"
    # Unchanged profile + jobs: nothing is re-assessed.
    calls = llm.calls
    await match(user, llm)
    assert llm.calls == calls


async def test_llm_errors_fall_back_to_keywords(user_client: AsyncClient) -> None:
    user = await setup_student(user_client)
    await seed(*jobs())
    llm = FakeLLM(fail=True)
    await match(user, llm)
    page = (await user_client.get("/api/matches", params={"min_score": 0})).json()
    assert page["total"] == 3 and all(m["method"] == "keyword" for m in page["items"])
    status = (await user_client.get("/api/matches/status")).json()
    assert "quota" in status["last_run"]["error"]


async def test_tailoring_requires_confirmed_facts(user_client: AsyncClient) -> None:
    user = await setup_student(user_client, confirm=False)
    await seed(make_job())
    await match(user)
    m = (await user_client.get("/api/matches", params={"min_score": 0})).json()["items"][0]
    resp = await user_client.post(f"/api/matches/{m['id']}/tailor")
    assert resp.status_code == 409


async def test_basic_tailoring_and_pdf(user_client: AsyncClient) -> None:
    user = await setup_student(user_client)
    await seed(make_job())
    await match(user)
    m = (await user_client.get("/api/matches", params={"min_score": 0})).json()["items"][0]
    out = (await user_client.post(f"/api/matches/{m['id']}/tailor")).json()
    assert out["method"] == "basic" and out["pdf_ready"] and not out["stale"]
    assert out["content"]["skills"][0] in ("Python", "FastAPI")  # job-relevant skills first
    assert out["cover_letter"].startswith("Dear Acme Labs hiring team")
    assert "Asha Verma" in out["cover_letter"]
    ats = out["ats"]  # read from the PDF itself
    assert "Python" in ats["matched"] and "FastAPI" in ats["matched"]
    assert "SQL" in ats["missing"] and 0 < ats["score"] <= 100
    assert {c["label"]: c["ok"] for c in ats["checks"]}["Fits on one page"] is True

    pdf = await user_client.get(f"/api/matches/{m['id']}/tailored/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert "Asha_Verma_Acme_Labs.pdf" in pdf.headers["content-disposition"]
    text = "".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages)
    assert "Asha Verma" in text and "Backend Intern" in text and "Campus Connect" in text
    assert "Telegram bot" in text and "Technology" in text  # no kerning splits ("T elegram")
    assert "• Built REST APIs" in text  # bullets stay in reading order

    edited = await user_client.put(
        f"/api/matches/{m['id']}/tailored/cover-letter",
        json={"cover_letter": "Dear team,\n\nMy own words here.\n\nAsha"},
    )
    assert edited.json()["cover_letter"].startswith("Dear team")

    # Editing facts marks the tailored resume as stale.
    facts = FACTS.model_copy(update={"skills": [*FACTS.skills, "Docker"]})
    await user_client.put("/api/profile/facts", json={"facts": facts.model_dump(), "confirm": True})
    assert (await user_client.get(f"/api/matches/{m['id']}/tailored")).json()["stale"] is True


async def test_llm_tailoring_is_guarded(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await setup_student(user_client)
    await seed(make_job())
    await match(user)
    monkeypatch.setattr(app.api.matches, "get_llm", lambda settings: FakeLLM())
    m = (await user_client.get("/api/matches", params={"min_score": 0})).json()["items"][0]
    out = (await user_client.post(f"/api/matches/{m['id']}/tailor")).json()
    assert out["method"] == "llm:fake"
    assert "Docker" not in out["content"]["skills"]
    assert out["content"]["experience"][0]["bullets"][0]["text"].startswith("Shipped")
    assert (
        out["content"]["projects"][0]["bullets"][0]["text"]
        == "Telegram bot that tracks shared expenses"
    )
    assert "keen to learn Docker" in out["cover_letter"]
    assert len(out["issues"]) >= 2


async def test_matches_are_private(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox, "a@example.com")
    user = await setup_student(client)
    await seed(make_job())
    await match(user)
    mid = (await client.get("/api/matches", params={"min_score": 0})).json()["items"][0]["id"]
    await client.post("/api/auth/logout")
    await signup_verified(client, outbox, "b@example.com")
    assert (
        await client.patch(f"/api/matches/{mid}", json={"decision": "dismissed"})
    ).status_code == 404
    assert (await client.post(f"/api/matches/{mid}/tailor")).status_code == 404
    assert (await client.get("/api/matches", params={"min_score": 0})).json()["total"] == 0


async def test_worker_match_all(user_client: AsyncClient) -> None:
    await setup_student(user_client)
    await seed(make_job())
    assert await app.workers.main.match_all({}) == 1
    async with SessionLocal() as s:
        assert len(list(await s.scalars(select(Match)))) == 1


async def test_easy_jobs_come_first_when_scores_are_close(user_client: AsyncClient) -> None:
    user = await setup_student(user_client)
    await seed(
        make_job(role="Backend Intern", source="careerlift", apply_kind="external",
                 apply_url="https://hdjq.fa.us2.oraclecloud.com/hcmUI/1"),
        make_job(role="Backend Intern", source="careerlift", apply_kind="email",
                 apply_url="mailto:hr@acme.in", company="Other Co"),
    )  # fmt: skip
    await match(user)
    page = (await user_client.get("/api/matches")).json()
    assert [m["job"]["effort"] for m in page["items"]] == ["email", "company_account"]


async def test_keyword_cutoff_is_lower_than_the_ai_cutoff(user_client: AsyncClient) -> None:
    user = await setup_student(user_client)
    await seed(*jobs()[:3])
    await match(user)
    async with SessionLocal() as s:
        by_role = {j.role: m for m, j in await s.execute(select(Match, Job).join(Job))}
        by_role["Backend Developer Intern"].score = 50  # keyword: above 46, below 65
        by_role["Frontend Intern"].score = 40  # keyword: below 46
        by_role["Marketing Intern"].score = 50
        by_role["Marketing Intern"].method = "llm:fake"  # AI: 50 is below 65
        await s.commit()
    shown = {m["job"]["role"] for m in (await user_client.get("/api/matches")).json()["items"]}
    assert shown == {"Backend Developer Intern"}
    # A score typed into the filter applies to everything, as given.
    page = (await user_client.get("/api/matches", params={"min_score": 40})).json()
    assert page["total"] == 3


async def test_match_feedback_is_kept_apart_from_dismissing(user_client: AsyncClient) -> None:
    user = await setup_student(user_client)
    await seed(*jobs()[:1])
    await match(user)
    item = (await user_client.get("/api/matches", params={"min_score": 0})).json()["items"][0]
    assert item["feedback"] == ""
    resp = await user_client.put(f"/api/matches/{item['id']}/feedback", json={"feedback": "useful"})
    assert resp.status_code == 200
    again = (await user_client.get("/api/matches", params={"min_score": 0})).json()["items"][0]
    assert again["feedback"] == "useful" and again["decision"] == "new"
    bad = await user_client.put(f"/api/matches/{item['id']}/feedback", json={"feedback": "x"})
    assert bad.status_code == 422
    stats = (await user_client.get("/api/admin/system")).json()["metrics"]["match_feedback"]
    assert stats == {"useful": 1, "not_useful": 0}


async def test_matches_carry_an_eligibility_answer(user_client: AsyncClient) -> None:
    user = await setup_student(user_client)
    await seed(
        make_job(role="Backend Intern", description="Build APIs. Minimum CGPA 9.5 required."),
        make_job(role="Backend Developer Intern", company="Beta", description="Build APIs."),
    )
    await match(user)
    page = (await user_client.get("/api/matches", params={"min_score": 0})).json()
    by_company = {m["job"]["company"]: m["reasons"] for m in page["items"]}
    strict, silent = by_company["Acme Labs"], by_company["Beta"]
    assert strict["eligibility"]["status"] == "no"
    assert any("9.5" in w for w in strict["warnings"])  # shown as a warning, job not hidden
    assert silent["eligibility"]["status"] == "unknown"


async def test_match_filters_and_sorting(user_client: AsyncClient) -> None:
    user = await setup_student(user_client)
    await seed(
        make_job(role="Backend Intern", company="Acme Labs", workplace="onsite", location="Pune",
                 stipend_min=10000, stipend_max=12000),
        make_job(role="Backend Intern", company="Remote Co", workplace="remote", location="Remote",
                 source="greenhouse", stipend_min=30000, stipend_max=40000),
        make_job(role="Backend Intern", company="Hybrid Inc", workplace="hybrid", location="Bengaluru",
                 stipend_min=None, stipend_max=None, skills=["Go"]),
    )  # fmt: skip
    await match(user)

    async def companies(**params: object) -> list[str]:
        page = (await user_client.get("/api/matches", params={"min_score": 0, **params})).json()
        return [m["job"]["company"] for m in page["items"]]

    assert set(await companies()) == {"Acme Labs", "Remote Co", "Hybrid Inc"}
    assert set(await companies(workplace=["remote", "hybrid"])) == {"Remote Co", "Hybrid Inc"}
    assert await companies(source="greenhouse") == ["Remote Co"]
    assert await companies(location="pune") == ["Acme Labs"]
    # A minimum stipend leaves out listings that don't state one.
    assert await companies(min_stipend=20000) == ["Remote Co"]
    assert await companies(q="hybrid") == ["Hybrid Inc"]
    assert await companies(q="go") == ["Hybrid Inc"]  # matches skills
    assert await companies(q="50%_") == []  # LIKE wildcards are literal
    assert (await companies(sort="stipend"))[:2] == ["Remote Co", "Acme Labs"]
    assert len(await companies(max_age_days=30)) == 3
    assert set(await companies(sort="oldest")) == {"Acme Labs", "Remote Co", "Hybrid Inc"}
    assert set(await companies(sort="effort")) == {"Acme Labs", "Remote Co", "Hybrid Inc"}
    bad = await user_client.get("/api/matches", params={"workplace": "space"})
    assert bad.status_code == 422


async def test_shared_key_scores_only_a_few_best_matches_a_day(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.config import get_settings
    from app.services.llm import _SharedKey

    monkeypatch.setattr(get_settings(), "shared_ai_matching_per_day", 1)
    user = await setup_student(user_client)
    await seed(*jobs())
    fake = FakeLLM()
    await match(user, _SharedKey(fake, metered=False))  # type: ignore[arg-type]
    assert fake.calls == 1  # three pass the filters; the shared key scores only the best one
    own = FakeLLM()
    await match(user, own)
    assert own.calls == 0  # nothing changed since, so nothing is scored again


async def test_rerun_skips_unchanged_jobs_but_drops_ones_flagged_risky(
    user_client: AsyncClient,
) -> None:
    user = await setup_student(user_client)
    await seed(*jobs())
    await match(user)
    async with SessionLocal() as s:
        matched = list(await s.scalars(select(Match).where(Match.user_id == user.id)))
        assert len(matched) == 3
        job = await s.get(Job, matched[0].job_id)
        assert job is not None
        job.flags = [*job.flags, "fee_required"]  # a later harvest found it asks for a fee
        await s.commit()
    await match(user)
    async with SessionLocal() as s:
        left = {m.job_id for m in await s.scalars(select(Match).where(Match.user_id == user.id))}
    assert matched[0].job_id not in left and len(left) == 2
    status = (await user_client.get("/api/matches/status")).json()
    assert status["last_run"]["passed"] == 2 and status["last_run"]["filtered"]["risky"] == 1


async def test_hourly_runs_check_only_new_jobs_until_the_daily_full_check(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services.matching import checkpoint, engine

    user = await setup_student(user_client)
    await seed(*jobs())
    await match(user)
    first = (await user_client.get("/api/matches/status")).json()["last_run"]
    assert first["filtered"] == {"remote_region": 1, "batch": 1}

    loaded: list[int] = []
    real_filter = engine.hard_filter

    def counting_filter(job: Job, prefs: object) -> str | None:
        loaded.append(1)
        return real_filter(job, prefs)  # type: ignore[arg-type]

    monkeypatch.setattr(engine, "hard_filter", counting_filter)
    # No slack window, so the listings seeded before the first run count as checked.
    monkeypatch.setattr(checkpoint, "SLACK", timedelta(0))
    async with SessionLocal() as s:
        new = make_job(role="Backend Engineering Intern")
        new.external_id, new.canonical_key, new.posted_at = "new-1", "k-new", datetime.now(UTC)
        s.add(new)
        await s.commit()
    await match(user)
    assert len(loaded) == 1  # only the new listing was loaded and filtered
    second = (await user_client.get("/api/matches/status")).json()["last_run"]
    assert second["passed"] == 4 and second["filtered"] == {"remote_region": 1, "batch": 1}

    # A changed profile checks every job again.
    loaded.clear()
    await user_client.put("/api/preferences", json={**PREFS, "remote_ok": False})
    await match(user)
    assert len(loaded) == 6
