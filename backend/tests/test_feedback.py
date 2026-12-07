from httpx import AsyncClient

from app.services.mail import MemoryTransport
from tests.conftest import PASSWORD, signup_verified


async def test_students_answer_and_only_admins_read(
    client: AsyncClient, outbox: MemoryTransport
) -> None:
    await signup_verified(client, outbox, "admin@example.com")  # first verified account is admin
    await client.post("/api/auth/logout")
    await signup_verified(client, outbox, "student@example.com")

    sent = await client.post(
        "/api/feedback",
        json={"topic": "too_few_jobs", "note": "  Need more design roles ", "page": "/jobs"},
    )
    assert sent.status_code == 200
    offsite = await client.post(
        "/api/feedback", json={"topic": "no_replies", "page": "https://evil.example"}
    )
    assert offsite.status_code == 200
    assert (await client.post("/api/feedback", json={"topic": "pay_us"})).status_code == 422
    assert (await client.get("/api/feedback")).status_code == 403

    await client.post("/api/auth/logout")
    await client.post("/api/auth/login", json={"email": "admin@example.com", "password": PASSWORD})
    summary = (await client.get("/api/feedback")).json()
    assert summary["counts"] == {"too_few_jobs": 1, "no_replies": 1}
    newest, oldest = summary["items"]
    assert oldest["note"] == "Need more design roles" and oldest["page"] == "/jobs"
    assert newest["page"] == ""  # only paths on this site are kept
    assert oldest["email"] == "student@example.com"


async def test_feedback_needs_sign_in(client: AsyncClient) -> None:
    assert (await client.post("/api/feedback", json={"topic": "too_few_jobs"})).status_code == 401
