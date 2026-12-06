from httpx import AsyncClient

from app.services.mail import MemoryTransport
from app.storage import user_dir
from tests.conftest import PASSWORD, RESUME_LINES, make_pdf, signup_verified


async def test_export_and_delete(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox)
    await client.put("/api/profile", json={"full_name": "Asha"})
    await client.post("/api/resumes", files={"file": ("r.pdf", make_pdf(RESUME_LINES))})
    await client.put("/api/settings", json={"smtp_password": "hunter22hunter22"})
    await client.post("/api/referrals", json={"company": "Razorpay", "role": "Backend Intern"})
    await client.put("/api/coding/codeforces", json={"handle": "asha_v"})

    data = (await client.get("/api/account/export")).json()
    assert data["profile"]["full_name"] == "Asha" and len(data["resumes"]) == 1
    assert data["referrals"][0]["company"] == "Razorpay"
    assert data["coding_profiles"][0]["handle"] == "asha_v"
    assert "hunter22" not in str(data)

    me = (await client.get("/api/auth/me")).json()
    folder = user_dir(me["id"])
    assert folder.exists()

    resp = await client.request("DELETE", "/api/account", json={"password": "wrong"})
    assert resp.status_code == 400
    resp = await client.request("DELETE", "/api/account", json={"password": PASSWORD})
    assert resp.status_code == 204
    assert not folder.exists()
    assert (await client.get("/api/auth/me")).status_code == 401
    resp = await client.post("/api/auth/login", json={"email": me["email"], "password": PASSWORD})
    assert resp.status_code == 401
