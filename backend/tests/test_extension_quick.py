"""'Fill my details' on a form FindIntern didn't prepare."""

from httpx import AsyncClient

from app.db import SessionLocal
from app.models import Resume
from app.storage import save_bytes
from tests.matching_helpers import make_job
from tests.test_applications import setup

# What extract_form.js reads from an Ashby form like the one students open straight from a site.
FIELDS = [
    {"key": "n:name", "kind": "text", "label": "Name", "required": True},
    {"key": "n:email", "kind": "email", "label": "Email", "required": True},
    {"key": "n:phone", "kind": "tel", "label": "Phone", "required": True},
    {"key": "i:resume", "kind": "file", "label": "Resume", "required": True},
    {"key": "i:school", "kind": "combobox", "label": "School", "required": True},
    {"key": "n:why", "kind": "textarea", "label": "Why do you want to work here?", "required": True},
    {"key": "n:gender", "kind": "select", "label": "Gender", "required": False,
     "options": ["Male", "Female", "Decline to self-identify"]},
]  # fmt: skip


async def _ext(client: AsyncClient) -> AsyncClient:
    token = (await client.post("/api/tokens", json={})).json()["token"]
    return AsyncClient(transport=client._transport, base_url="http://test",  # type: ignore[attr-defined]
                       headers={"Authorization": f"Bearer {token}"})  # fmt: skip


async def test_fills_any_form_from_the_profile(user_client: AsyncClient) -> None:
    user = await setup(user_client)
    ext = await _ext(user_client)
    url = "https://jobs.ashbyhq.com/pebl/10c7b7d7-835c-46a9-b107-81577ed3c4a0/application"
    res = await ext.post("/api/extension/quick-plan", json={"url": url, "fields": FIELDS})
    assert res.status_code == 200, res.text
    plan = res.json()
    values = {i["label"]: i["value"] for i in plan["items"]}
    assert values["Name"] == "Asha Verma" and values["Email"] == "student@example.com"
    assert values["Phone"] == "+91 98765 43210"
    assert values["School"] == "Example Institute of Technology"
    assert values["Gender"] == "Decline to self-identify"
    assert plan["open_questions"] == ["Why do you want to work here?"]  # never made up
    assert plan["resume_id"] is None and plan["role"] == ""  # no resume, unknown listing

    # With a PDF resume, and the listing known to FindIntern, the resume comes along.
    async with SessionLocal() as s:
        path = save_bytes(user.id, "resumes", "cv.pdf", b"%PDF-1.4 test")
        s.add(Resume(user_id=user.id, label="cv", filename="cv.pdf", storage_path=path,
                     size_bytes=13, sha256="0" * 64, text="python", status="extracted"))  # fmt: skip
        s.add(make_job(role="DevSecOps Intern", source="ashby", board="pebl",
                       external_id="10c7b7d7-835c-46a9-b107-81577ed3c4a0", canonical_key="pebl"))  # fmt: skip
        await s.commit()
    plan = (await ext.post("/api/extension/quick-plan", json={"url": url, "fields": FIELDS})).json()
    assert plan["role"] == "DevSecOps Intern" and plan["resume_id"]
    pdf = await ext.get(f"/api/extension/resumes/{plan['resume_id']}")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


async def test_quick_plan_refuses_blocked_sites_and_empty_profiles(
    user_client: AsyncClient,
) -> None:
    ext = await _ext(user_client)
    empty = await ext.post("/api/extension/quick-plan",
                           json={"url": "https://acme.example/apply", "fields": FIELDS})  # fmt: skip
    assert empty.status_code == 404 and "Upload your resume" in empty.json()["detail"]
    await setup(user_client)
    blocked = await ext.post("/api/extension/quick-plan",
                             json={"url": "https://www.linkedin.com/jobs/1", "fields": FIELDS})  # fmt: skip
    assert blocked.status_code == 403
    other = await AsyncClient(transport=user_client._transport, base_url="http://test").get(  # type: ignore[attr-defined]
        "/api/extension/resumes/00000000-0000-0000-0000-000000000000"
    )
    assert other.status_code == 401
