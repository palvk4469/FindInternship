"""Career paths: valid content, real links, honest demand figures."""

import re
from datetime import UTC, datetime

import pytest
from httpx import AsyncClient

from app.db import SessionLocal
from app.services import paths
from app.services.resume.extract import KNOWN_SKILLS
from tests.matching_helpers import make_job


def test_every_path_loads_with_steps_resources_and_a_project() -> None:
    loaded = paths.load_all()
    assert {"backend", "fullstack", "data-ml"} <= set(loaded)
    for path in loaded.values():
        ids = [s.id for s in path.steps]
        assert len(ids) == len(set(ids)), path.id
        for step in path.steps:
            assert step.resources and step.project and step.why, (path.id, step.id)
            assert all(str(r.url).startswith("https://") for r in step.resources)


def test_skills_are_ones_we_can_count_in_listings() -> None:
    for path in paths.load_all().values():
        for step in path.steps:
            for skill in step.skills:
                assert skill in KNOWN_SKILLS, (path.id, step.id, skill)


def test_paths_do_not_copy_roadmap_sh() -> None:
    """roadmap.sh's license forbids reusing its text, so we link to it at most."""
    for path in paths.load_all().values():
        text = " ".join(f"{s.title} {s.why} {s.project}" for s in path.steps)
        assert "roadmap.sh" not in text.lower()
        assert not re.search(r"\bkamran", text, re.I)


async def _seed(count: int, with_docker: int) -> None:
    async with SessionLocal() as s:
        for i in range(count):
            docker = "We use Docker daily." if i < with_docker else "We review code."
            job = make_job(
                role="Backend Intern", external_id=f"p{i}", canonical_key=f"k{i}",
                skills=[], description=f"Build APIs in Python. {docker}",
            )  # fmt: skip
            job.posted_at = datetime.now(UTC)
            s.add(job)
        await s.commit()
    paths.reset_cache()


async def test_demand_comes_from_real_listings(client: AsyncClient) -> None:
    await _seed(count=25, with_docker=10)
    body = (await client.get("/api/paths/backend")).json()
    assert body["listings_counted"] == 25
    docker = next(s for s in body["steps"] if s["id"] == "docker")
    assert docker["demand"] == {"Docker": 40}  # 10 of 25
    git = next(s for s in body["steps"] if s["id"] == "git")
    assert git["demand"]["Git"] == 0


async def test_only_technical_internships_are_counted(client: AsyncClient) -> None:
    await _seed(count=25, with_docker=10)
    async with SessionLocal() as s:
        for i in range(30):  # marketing internships mention no technology
            s.add(make_job(role="Marketing Intern", external_id=f"m{i}", canonical_key=f"m{i}",
                           skills=[], description="Write social media posts."))  # fmt: skip
        await s.commit()
    paths.reset_cache()
    body = (await client.get("/api/paths/backend")).json()
    assert body["listings_counted"] == 25  # not 55
    python = next(s for s in body["steps"] if s["id"] == "python")
    assert python["demand"] == {"Python": 100}


async def test_no_percentage_from_too_few_listings(client: AsyncClient) -> None:
    await _seed(count=5, with_docker=5)
    body = (await client.get("/api/paths/backend")).json()
    docker = next(s for s in body["steps"] if s["id"] == "docker")
    assert docker["demand"] == {"Docker": None}


async def test_list_and_unknown_path(client: AsyncClient) -> None:
    listed = (await client.get("/api/paths")).json()
    assert {p["id"] for p in listed} >= {"backend", "fullstack", "data-ml"}
    assert all(p["steps"] > 0 for p in listed)
    assert (await client.get("/api/paths/nope")).status_code == 404


@pytest.fixture(autouse=True)
def _fresh_cache() -> None:
    paths.reset_cache()
