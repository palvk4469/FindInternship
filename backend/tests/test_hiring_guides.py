"""How companies say they hire: the hand-checked guide file, and the job, prep and match screens
that show it."""

from datetime import date, timedelta

from httpx import AsyncClient

from app.db import SessionLocal
from app.services.companies import STALE_AFTER, guide_for, has_process, load
from tests.matching_helpers import make_job


def test_every_guide_is_sourced_and_keyed_once() -> None:
    guides = load().companies
    assert len({g.id for g in guides}) == len(guides)
    for g in guides:
        assert g.sources, g.id
        assert g.last_verified <= date.today(), g.id


def test_guides_are_found_by_any_name_the_jobs_use() -> None:
    today = date(2026, 12, 8)
    amazon = guide_for("amazon web", today)  # "Amazon Web Services" without "services"
    assert amazon is not None and amazon.id == "amazon"
    assert guide_for("aws", today) is amazon
    meta = guide_for("facebook", today)
    assert meta is not None and meta.id == "meta"
    assert guide_for("acme", today) is None


def test_old_guides_are_hidden() -> None:
    checked = guide_for("google", date(2026, 12, 8)).last_verified  # type: ignore[union-attr]
    assert guide_for("google", checked + STALE_AFTER) is not None
    assert guide_for("google", checked + STALE_AFTER + timedelta(days=1)) is None


def test_careers_links_alone_are_not_a_process() -> None:
    today = date(2026, 12, 8)
    assert has_process(guide_for("openai", today))
    assert not has_process(guide_for("netflix", today))
    assert not has_process(None)


async def _add(**kw: object) -> str:
    async with SessionLocal() as s:
        job = make_job(**kw)
        s.add(job)
        await s.commit()
        return str(job.id)


async def test_job_details_and_prep_carry_the_guide(user_client: AsyncClient) -> None:
    openai = await _add(company="OpenAI", role="Software Engineer, New Grad", job_type="full_time")
    acme = await _add(company="Acme Labs", external_id="2", url="https://example.com/j/2")

    detail = (await user_client.get(f"/api/jobs/{openai}")).json()
    assert detail["hiring"]["name"] == "OpenAI"
    assert detail["hiring"]["stages"][0].startswith("Résumé review")
    assert (await user_client.get(f"/api/jobs/{acme}")).json()["hiring"] is None

    pack = (await user_client.get("/api/prep", params={"job": openai})).json()
    assert pack["hiring"]["sources"] == ["https://openai.com/interview-guide/"]
    assert any("new graduates" in q for q in pack["ask_them"])
    pack = (await user_client.get("/api/prep", params={"job": acme})).json()
    assert pack["hiring"] is None
    assert any("interns" in q for q in pack["ask_them"])


async def test_matches_say_when_a_guide_exists(user_client: AsyncClient) -> None:
    from tests.test_applications import add_jobs, match_ids, setup

    user = await setup(user_client)
    await add_jobs(make_job(company="Stripe", role="Backend Developer Intern"))
    await match_ids(user)
    items = (await user_client.get("/api/matches", params={"min_score": "0"})).json()["items"]
    by_company = {m["job"]["company"]: m["has_guide"] for m in items}
    assert by_company["Stripe"] is True
    assert not any(v for k, v in by_company.items() if k != "Stripe")
