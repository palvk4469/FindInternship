import uuid

from httpx import AsyncClient
from sqlalchemy import select, update

from app.db import SessionLocal
from app.models import Application
from app.services.applying.service import finish_draft
from tests.matching_helpers import make_job
from tests.test_applications import add_jobs, match_ids, setup


async def _form_application(client: AsyncClient) -> str:
    user = await setup(client)
    await add_jobs(make_job(role="Backend Developer Intern", source="greenhouse", board="acme",
                            external_id="4567", apply_kind="ats_form",
                            apply_url="https://acme.example/careers?gh_jid=4567"))  # fmt: skip
    mid = (await match_ids(user))["Backend Developer Intern"]
    app = (await client.post("/api/applications", json={"match_id": mid})).json()
    plan = [
        {"key": "i:first_name", "kind": "text", "label": "First Name", "required": True,
         "options": [], "value": "Asha", "source": "profile", "status": "filled", "note": ""},
        {"key": "i:resume", "kind": "file", "label": "Resume", "required": True, "options": [],
         "value": "resume", "source": "resume", "status": "filled", "note": ""},
        {"key": "i:q1", "kind": "textarea", "label": "Why us?", "required": True, "options": [],
         "value": "", "source": "", "status": "needs_answer", "note": ""},
    ]  # fmt: skip
    async with SessionLocal() as s:
        await finish_draft(s, uuid.UUID(app["id"]))  # the form reader drafts first in the worker
        await s.execute(update(Application).values(form_plan=plan, status="needs_action",
                                                   student_submits=True))  # fmt: skip
        await s.commit()
    return str(app["id"])


async def test_tokens_and_kit(user_client: AsyncClient) -> None:
    app_id = await _form_application(user_client)
    created = (await user_client.post("/api/tokens", json={"name": "Chrome"})).json()
    token = created["token"]
    assert token.startswith("fi_") and created["prefix"] == token[:10]
    listed = (await user_client.get("/api/tokens")).json()
    assert [t["name"] for t in listed] == ["Chrome"] and "token" not in listed[0]

    # The extension calls with the token only (no cookie), from its own origin.
    ext = AsyncClient(transport=user_client._transport, base_url="http://test",  # type: ignore[attr-defined]
                      headers={"Authorization": f"Bearer {token}",
                               "Origin": "chrome-extension://abcdef"})  # fmt: skip
    assert (await ext.get("/api/extension/ping")).json()["email"] == "student@example.com"
    # A Greenhouse form embedded on the company's own careers page is matched by gh_jid.
    kit = (
        await ext.get(
            "/api/extension/kit", params={"url": "https://acme.example/careers?gh_jid=4567#app"}
        )
    ).json()
    assert kit["application_id"] == app_id and kit["company"] == "Acme Labs"
    assert [i["label"] for i in kit["items"]] == ["First Name"]  # files and open questions excluded
    assert kit["open_questions"] == ["Why us?"]
    pdf = await ext.get(f"/api/extension/applications/{app_id}/resume")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    done = await ext.post(f"/api/extension/applications/{app_id}/submitted")
    assert done.status_code == 200
    detail = (await user_client.get(f"/api/applications/{app_id}")).json()
    assert detail["status"] == "submitted" and detail["events"][-1]["actor"] == "student"
    missing = await ext.get("/api/extension/kit", params={"url": "https://other.example/apply"})
    assert missing.status_code == 404

    # Revoked tokens stop working immediately.
    await user_client.delete(f"/api/tokens/{created['id']}")
    assert (await ext.get("/api/extension/ping")).status_code == 401
    bad = AsyncClient(transport=user_client._transport, base_url="http://test",  # type: ignore[attr-defined]
                      headers={"Authorization": "Bearer fi_not-a-real-token"})  # fmt: skip
    assert (await bad.get("/api/extension/ping")).status_code == 401
    assert (await user_client.get("/api/extension/ping")).status_code == 401  # cookies don't count


async def test_token_is_stored_hashed(user_client: AsyncClient) -> None:
    token = (await user_client.post("/api/tokens", json={})).json()["token"]
    from app.models import PersonalToken

    async with SessionLocal() as s:
        row = await s.scalar(select(PersonalToken))
        assert row is not None and token not in row.token_hash and len(row.token_hash) == 64
        assert uuid.UUID(str(row.user_id))


async def test_kit_for_an_internshala_application(user_client: AsyncClient) -> None:
    from app.models import SavedAnswer

    user = await setup(user_client)
    listing = "https://internshala.com/internship/detail/backend-development-internship-at-acme-labs1765432100"
    await add_jobs(make_job(role="Backend Developer Intern", source="internshala",
                            apply_kind="portal", url=listing, apply_url=listing))  # fmt: skip
    mid = (await match_ids(user))["Backend Developer Intern"]
    app_id = (await user_client.post("/api/applications", json={"match_id": mid})).json()["id"]
    async with SessionLocal() as s:
        s.add(SavedAnswer(user_id=user.id, question_key="confirm your availability",
                          question="Confirm your availability", answer="Yes"))  # fmt: skip
        await s.commit()
    token = (await user_client.post("/api/tokens", json={})).json()["token"]
    ext = AsyncClient(transport=user_client._transport, base_url="http://test",  # type: ignore[attr-defined]
                      headers={"Authorization": f"Bearer {token}"})  # fmt: skip

    # The apply form's address carries the listing's slug.
    form = "https://internshala.com/application/form/backend-development-internship-at-acme-labs1765432100"
    kit = (await ext.get("/api/extension/kit", params={"url": form})).json()
    assert kit["application_id"] == app_id and kit["channel"] == "handoff"
    assert kit["cover_letter"].startswith("Dear Acme Labs")
    assert kit["answers"] == [{"question": "Confirm your availability", "answer": "Yes"}]

    # Elsewhere on the site the student picks the application from a short list.
    other = "https://internshala.com/student/dashboard"
    assert (await ext.get("/api/extension/kit", params={"url": other})).status_code == 404
    listed = (await ext.get("/api/extension/handoffs")).json()
    assert listed == [{"application_id": app_id, "role": "Backend Developer Intern",
                       "company": "Acme Labs"}]  # fmt: skip
    picked = await ext.get("/api/extension/kit", params={"url": other, "application_id": app_id})
    assert picked.json()["application_id"] == app_id

    # Never on sites whose terms forbid such tools, whatever the student picked.
    for url in ("https://in.indeed.com/viewjob?jk=1", "https://www.linkedin.com/jobs/view/1"):
        blocked = await ext.get("/api/extension/kit", params={"url": url, "application_id": app_id})
        assert blocked.status_code == 403 and "paste it yourself" in blocked.json()["detail"]

    # Someone else's application can't be picked.
    assert (
        await ext.get(
            "/api/extension/kit", params={"url": other, "application_id": str(uuid.uuid4())}
        )
    ).status_code == 404

    # Once marked as applied it drops off the list.
    assert (await ext.post(f"/api/extension/applications/{app_id}/submitted")).status_code == 200
    assert (await ext.get("/api/extension/handoffs")).json() == []


async def test_kit_waits_for_the_letter(user_client: AsyncClient) -> None:
    user = await setup(user_client)
    listing = "https://internshala.com/internship/detail/data-analyst-internship-at-pixel1765432199"
    await add_jobs(make_job(role="Data Analyst Intern", source="internshala", apply_kind="portal",
                            url=listing, apply_url=listing))  # fmt: skip
    mid = (await match_ids(user))["Data Analyst Intern"]
    app_id = (await user_client.post("/api/applications", json={"match_id": mid})).json()["id"]
    async with SessionLocal() as s:
        await s.execute(update(Application).values(body="", error=""))
        await s.commit()
    token = (await user_client.post("/api/tokens", json={})).json()["token"]
    ext = AsyncClient(transport=user_client._transport, base_url="http://test",  # type: ignore[attr-defined]
                      headers={"Authorization": f"Bearer {token}"})  # fmt: skip
    res = await ext.get("/api/extension/kit", params={"url": listing})
    assert res.status_code == 409 and "still writing" in res.json()["detail"]
    async with SessionLocal() as s:
        await s.execute(update(Application).values(error="No AI key."))
        await s.commit()
    kit = (await ext.get("/api/extension/kit", params={"url": listing})).json()
    assert kit["application_id"] == app_id and kit["cover_letter"] == ""
