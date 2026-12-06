"""Every endpoint that takes an id must refuse another student's ids."""

import re
import uuid

from httpx import AsyncClient
from sqlalchemy import select

from app.db import SessionLocal
from app.main import app
from app.models import (
    Application,
    Job,
    Match,
    PlatformReview,
    ReferralLead,
    Resume,
    SavedAnswer,
    Watch,
)
from app.services.mail import MemoryTransport
from tests.conftest import RESUME_LINES, make_pdf, signup_verified
from tests.matching_helpers import FACTS, make_job

# Shared, non-personal resources (anyone signed in may read or vote on them).
PUBLIC = {"/api/jobs/{job_id}", "/api/paths/{path_id}", "/api/reviews/{review_id}/helpful"}
# Keyed by the caller's own account plus a public program id: nothing of A's to reach.
OWN_ONLY = {"/api/programs/{program_id}/reminder", "/api/companies/{company_norm}/contacts"}
ADMIN_ONLY = {
    "/api/boards/{board_id}",
    "/api/sources/{name}",
    "/api/sources/{name}/run",
    "/api/suggestions/{suggestion_id}",
    "/api/suggestions/{suggestion_id}/check",
    "/api/reviews/{review_id}",
}


async def test_no_cross_user_access(client: AsyncClient, outbox: MemoryTransport) -> None:
    # Student A creates one of everything.
    await signup_verified(client, outbox, "a@example.com")
    await client.put("/api/profile", json={"full_name": "A"})
    await client.put("/api/profile/facts", json={"facts": FACTS.model_dump(), "confirm": True})
    await client.put("/api/preferences", json={"roles": ["Backend Intern"]})
    resume = (
        await client.post("/api/resumes", files={"file": ("r.pdf", make_pdf(RESUME_LINES))})
    ).json()
    token = (await client.post("/api/tokens", json={"name": "a"})).json()
    watch = (await client.post("/api/watches", json={"company": "Acme"})).json()
    contact = (
        await client.post("/api/contacts", json={"company": "Acme", "email": "cto@acme.example"})
    ).json()
    outreach = (
        await client.post(
            "/api/outreach", json={"company": "Acme", "to_address": "cto@acme.example"}
        )
    ).json()
    support = (await client.post("/api/support", json={"kind": "github_star"})).json()
    async with SessionLocal() as s:
        job = make_job(apply_kind="external", apply_url="https://acme.example/jobs/1")
        s.add(job)
        await s.flush()
        user_a = (await client.get("/api/auth/me")).json()["id"]
        match = Match(user_id=user_a, job_id=job.id, score=80, keyword_score=80, method="keyword",
                      reasons={}, profile_hash="x")  # fmt: skip
        s.add(match)
        await s.commit()
    await client.post("/api/applications", json={"match_id": str(match.id)})
    async with SessionLocal() as s:
        app_a = await s.scalar(select(Application))
        s.add(SavedAnswer(user_id=user_a, question_key="q", question="Q", answer="A"))
        await s.commit()
        answer = await s.scalar(select(SavedAnswer))
        assert app_a and answer
    review = (
        await client.put(
            "/api/reviews/mine",
            json={"author_name": "A", "rating": 4, "comment": "Helped me find roles."},
        )
    ).json()
    lead = (await client.post("/api/referrals", json={"company": "Acme"})).json()
    ids = {"platform": "codeforces", "lead_id": lead["id"], "review_id": review["id"], "action_id": support["id"], "resume_id": resume["id"], "match_id": str(match.id), "app_id": str(app_a.id),
           "answer_id": str(answer.id), "token_id": token["id"], "job_id": str(job.id),
           "board_id": "00000000-0000-0000-0000-000000000000", "name": "lever",
           "watch_id": watch["id"], "contact_id": contact["id"], "outreach_id": outreach["id"], "suggestion_id": "00000000-0000-0000-0000-000000000000"}  # fmt: skip

    # Student B (not an admin) tries every route with A's ids.
    await client.post("/api/auth/logout")
    await signup_verified(client, outbox, "b@example.com")
    b_token = (await client.post("/api/tokens", json={"name": "b"})).json()["token"]
    checked = 0
    # The OpenAPI schema lists every route, including those in included routers.
    for template, operations in app.openapi()["paths"].items():
        if "{" not in template or template in PUBLIC | OWN_ONLY:
            continue
        path = re.sub(r"\{(\w+)\}", lambda m: ids[m.group(1)], template)
        headers = {"Authorization": f"Bearer {b_token}"} if "/extension/" in template else {}
        for method in operations:
            resp = await client.request(method.upper(), path, headers=headers, json={})
            allowed = {403} if template in ADMIN_ONLY else {404, 422}
            assert resp.status_code in allowed, (method, template, resp.status_code, resp.text)
            checked += 1
    assert checked >= 20

    # And A's data is untouched.
    async with SessionLocal() as s:
        assert await s.get(Resume, resume["id"]) is not None
        assert (await s.get(Application, app_a.id)).status == "needs_action"  # type: ignore[union-attr]
        assert await s.get(Job, job.id) is not None
        assert await s.get(Watch, watch["id"]) is not None
        assert await s.get(PlatformReview, uuid.UUID(review["id"])) is not None
        assert await s.get(ReferralLead, uuid.UUID(lead["id"])) is not None
