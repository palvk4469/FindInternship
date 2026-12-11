from httpx import AsyncClient

from app.services.mail import MemoryTransport
from tests.conftest import RESUME_LINES, make_pdf, signup_verified


async def upload(client: AsyncClient, data: bytes, name: str = "resume.pdf", label: str = ""):
    return await client.post(
        "/api/resumes", files={"file": (name, data, "application/pdf")}, params={"label": label}
    )


async def test_upload_list_download_delete(user_client: AsyncClient) -> None:
    pdf = make_pdf(RESUME_LINES)
    resp = await upload(user_client, pdf, "Backend Resume.pdf")
    assert resp.status_code == 201, resp.text
    resume = resp.json()
    assert resume["label"] == "Backend Resume" and resume["status"] == "uploaded"
    assert resume["page_count"] == 1

    listed = (await user_client.get("/api/resumes")).json()
    assert [r["id"] for r in listed] == [resume["id"]]
    file = await user_client.get(f"/api/resumes/{resume['id']}/file")
    assert file.status_code == 200 and file.content == pdf

    resp = await user_client.patch(
        f"/api/resumes/{resume['id']}", json={"label": "Backend", "tags": ["Backend", "python"]}
    )
    assert resp.json()["tags"] == ["backend", "python"]

    assert (await user_client.delete(f"/api/resumes/{resume['id']}")).status_code == 204
    assert (await user_client.get("/api/resumes")).json() == []


async def test_rejects_bad_files(user_client: AsyncClient) -> None:
    resp = await upload(user_client, b"hello, I am not a pdf", "resume.docx")
    assert resp.status_code == 422 and "isn't a PDF" in resp.json()["detail"]
    resp = await upload(user_client, b"%PDF-1.4 garbage garbage")
    assert resp.status_code == 422 and "damaged" in resp.json()["detail"]
    resp = await upload(user_client, b"%PDF-" + b"0" * (5 * 1024 * 1024 + 10))
    assert resp.status_code == 422 and "5 MB" in resp.json()["detail"]


async def test_duplicate_upload(user_client: AsyncClient) -> None:
    pdf = make_pdf(RESUME_LINES)
    assert (await upload(user_client, pdf)).status_code == 201
    resp = await upload(user_client, pdf, "copy.pdf")
    assert resp.status_code == 409


async def test_scanned_pdf_flagged(user_client: AsyncClient) -> None:
    resp = await upload(user_client, make_pdf(["Asha"]))
    assert resp.status_code == 201
    assert resp.json()["status"] == "needs_review" and "scanned" in resp.json()["error"]
    resp = await user_client.post(f"/api/resumes/{resp.json()['id']}/extract")
    assert resp.status_code == 422


async def test_basic_extraction_and_merge(
    user_client: AsyncClient, enqueued: list[tuple[str, tuple[object, ...]]]
) -> None:
    resume = (await upload(user_client, make_pdf(RESUME_LINES))).json()
    # No LLM key is configured in tests, so "auto" falls back to the heuristic.
    resp = await user_client.post(f"/api/resumes/{resume['id']}/extract")
    assert resp.status_code == 200, resp.text
    result = resp.json()
    assert result["contact"]["email"] == "asha.verma@example.com"
    assert result["contact"]["full_name"] == "Asha Verma"
    assert "github.com/ashaverma" in result["contact"]["links"]["github"]
    skills = result["facts"]["skills"]
    assert {"Python", "React", "Node.js", "Docker", "FastAPI", "PostgreSQL"} <= set(skills)
    assert "C" not in skills and "R" not in skills  # no false matches on single letters

    # The first read fills an empty profile by itself: a student who leaves right after the
    # upload still gets preferences and matches. Matching starts at once.
    profile = (await user_client.get("/api/profile")).json()
    assert profile["full_name"] == "Asha Verma" and "Python" in profile["facts"]["skills"]
    assert profile["facts_confirmed_at"] is None
    assert [name for name, _ in enqueued] == ["match_user"]
    prefs = (await user_client.get("/api/preferences")).json()
    assert prefs["roles"] and prefs["job_types"]

    # Adding it again, as the page does next, changes nothing.
    merged = (await user_client.post(f"/api/resumes/{resume['id']}/merge")).json()
    assert merged["facts"]["skills"] == profile["facts"]["skills"]
    assert len(merged["facts"]["experience"]) == len(profile["facts"]["experience"])


async def test_resumes_are_private(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox, "a@example.com")
    resume = (await upload(client, make_pdf(RESUME_LINES))).json()
    await client.post("/api/auth/logout")
    await signup_verified(client, outbox, "b@example.com")
    assert (await client.get(f"/api/resumes/{resume['id']}/file")).status_code == 404
    assert (await client.delete(f"/api/resumes/{resume['id']}")).status_code == 404
    assert (await client.get("/api/resumes")).json() == []


async def test_a_later_resume_waits_for_the_student(
    user_client: AsyncClient, enqueued: list[tuple[str, tuple[object, ...]]]
) -> None:
    """Only an empty profile takes a read by itself; later resumes are added when asked."""
    first = (await upload(user_client, make_pdf(RESUME_LINES))).json()
    await user_client.post(f"/api/resumes/{first['id']}/extract")
    before = (await user_client.get("/api/profile")).json()["facts"]["skills"]
    enqueued.clear()
    second = (await upload(user_client, make_pdf([*RESUME_LINES, "Skills: Kotlin, Swift"]))).json()
    await user_client.post(f"/api/resumes/{second['id']}/extract")
    assert (await user_client.get("/api/profile")).json()["facts"]["skills"] == before
    assert enqueued == []
