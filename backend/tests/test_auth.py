from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import update

from app.db import SessionLocal
from app.models import EmailOTP
from app.services.mail import MemoryTransport
from tests.conftest import PASSWORD, last_code, signup_verified

EMAIL = "student@example.com"


async def test_signup_verify_and_me(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox)
    me = (await client.get("/api/auth/me")).json()
    assert me["email"] == EMAIL and me["verified"] is True
    assert me["onboarding"] == {
        "profile": False,
        "resumes": False,
        "facts_confirmed": False,
        "preferences": False,
        "email": False,
        "llm": False,
    }
    assert me["own_llm"] is False and me["has_extension"] is False
    # The code was sent as both plain text and HTML.
    assert outbox.outbox[0].get_body(preferencelist=("html",)) is not None


async def test_email_is_normalized(client: AsyncClient, outbox: MemoryTransport) -> None:
    await client.post(
        "/api/auth/signup", json={"email": "  Student@Example.COM ", "password": PASSWORD}
    )
    assert outbox.outbox[-1]["To"] == EMAIL


async def test_wrong_code_counts_attempts_then_locks(
    client: AsyncClient, outbox: MemoryTransport
) -> None:
    await client.post("/api/auth/signup", json={"email": EMAIL, "password": PASSWORD})
    good = last_code(outbox, EMAIL)
    bad = "000000" if good != "000000" else "111111"
    for left in (4, 3, 2, 1):
        resp = await client.post("/api/auth/verify", json={"email": EMAIL, "code": bad})
        assert resp.status_code == 400 and f"{left} attempt" in resp.json()["detail"]
    resp = await client.post("/api/auth/verify", json={"email": EMAIL, "code": bad})
    assert "Too many" in resp.json()["detail"]
    # Even the right code no longer works once the attempts are used up.
    resp = await client.post("/api/auth/verify", json={"email": EMAIL, "code": good})
    assert resp.status_code == 400


async def test_expired_code_rejected(client: AsyncClient, outbox: MemoryTransport) -> None:
    await client.post("/api/auth/signup", json={"email": EMAIL, "password": PASSWORD})
    async with SessionLocal() as s:
        await s.execute(
            update(EmailOTP).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
        await s.commit()
    resp = await client.post(
        "/api/auth/verify", json={"email": EMAIL, "code": last_code(outbox, EMAIL)}
    )
    assert resp.status_code == 400 and "expired" in resp.json()["detail"]


async def test_resend_is_throttled_silently(client: AsyncClient, outbox: MemoryTransport) -> None:
    await client.post("/api/auth/signup", json={"email": EMAIL, "password": PASSWORD})
    first = last_code(outbox, EMAIL)
    resp = await client.post("/api/auth/resend", json={"email": EMAIL})
    assert resp.status_code == 202
    assert len(outbox.outbox) == 1  # within the cooldown: no second email
    async with SessionLocal() as s:
        await s.execute(
            update(EmailOTP).values(created_at=datetime.now(UTC) - timedelta(minutes=2))
        )
        await s.commit()
    await client.post("/api/auth/resend", json={"email": EMAIL})
    second = last_code(outbox, EMAIL)
    assert len(outbox.outbox) == 2
    if first != second:  # only the newest code is valid
        resp = await client.post("/api/auth/verify", json={"email": EMAIL, "code": first})
        assert resp.status_code == 400
    resp = await client.post("/api/auth/verify", json={"email": EMAIL, "code": second})
    assert resp.status_code == 200


async def test_no_account_enumeration(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox)
    taken = await client.post("/api/auth/signup", json={"email": EMAIL, "password": PASSWORD})
    fresh = await client.post(
        "/api/auth/signup", json={"email": "new@example.com", "password": PASSWORD}
    )
    assert taken.status_code == fresh.status_code == 202
    assert taken.json() == fresh.json()
    assert outbox.outbox[-2]["Subject"] == "You already have a FindIntern account"
    unknown = await client.post("/api/auth/password/forgot", json={"email": "nobody@example.com"})
    known = await client.post("/api/auth/password/forgot", json={"email": EMAIL})
    assert unknown.json() == known.json()


async def test_password_rules(client: AsyncClient) -> None:
    resp = await client.post("/api/auth/signup", json={"email": EMAIL, "password": "short"})
    assert resp.status_code == 422
    resp = await client.post("/api/auth/signup", json={"email": EMAIL, "password": EMAIL})
    assert resp.status_code == 422
    resp = await client.post("/api/auth/signup", json={"email": EMAIL, "password": "aaaaaaaaaa"})
    assert resp.status_code == 422


async def test_login_unverified_resends_code(client: AsyncClient, outbox: MemoryTransport) -> None:
    await client.post("/api/auth/signup", json={"email": EMAIL, "password": PASSWORD})
    async with SessionLocal() as s:
        await s.execute(
            update(EmailOTP).values(created_at=datetime.now(UTC) - timedelta(minutes=2))
        )
        await s.commit()
    resp = await client.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert resp.status_code == 403 and resp.json()["detail"] == "email_not_verified"
    assert len(outbox.outbox) == 2


async def test_login_lockout(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox)
    await client.post("/api/auth/logout")
    for _ in range(5):
        resp = await client.post(
            "/api/auth/login", json={"email": EMAIL, "password": "wrong-password"}
        )
        assert resp.status_code == 401
    resp = await client.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert resp.status_code == 429


async def test_logout_and_unknown_user(client: AsyncClient, outbox: MemoryTransport) -> None:
    await signup_verified(client, outbox)
    await client.post("/api/auth/logout")
    assert (await client.get("/api/auth/me")).status_code == 401
    resp = await client.post(
        "/api/auth/login", json={"email": "x@example.com", "password": PASSWORD}
    )
    assert resp.status_code == 401
    resp = await client.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert resp.status_code == 200


async def test_reset_password_signs_out_other_sessions(
    client: AsyncClient, outbox: MemoryTransport
) -> None:
    await signup_verified(client, outbox)
    old_cookie = client.cookies.get("fi_session")
    await client.post("/api/auth/password/forgot", json={"email": EMAIL})
    resp = await client.post(
        "/api/auth/password/reset",
        json={"email": EMAIL, "code": last_code(outbox, EMAIL), "new_password": "a brand new pass"},
    )
    assert resp.status_code == 200
    # The pre-reset cookie is no longer accepted.
    client.cookies.set("fi_session", old_cookie or "")
    assert (await client.get("/api/auth/me")).status_code == 401
    resp = await client.post(
        "/api/auth/login", json={"email": EMAIL, "password": "a brand new pass"}
    )
    assert resp.status_code == 200


async def test_cross_origin_writes_blocked(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
        headers={"Origin": "https://evil.example"},
    )
    assert resp.status_code == 403


async def test_login_upgrades_an_old_password_hash(
    client: AsyncClient, outbox: MemoryTransport
) -> None:
    from argon2 import PasswordHasher

    from app.models import User
    from app.security import password_needs_rehash

    await signup_verified(client, outbox)
    await client.post("/api/auth/logout")
    old = PasswordHasher().hash(PASSWORD)  # the library's 64 MiB default, used before
    async with SessionLocal() as s:
        await s.execute(update(User).values(password_hash=old))
        await s.commit()
    resp = await client.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert resp.status_code == 200
    async with SessionLocal() as s:
        stored = (await s.execute(User.__table__.select())).first().password_hash
    assert stored != old and not password_needs_rehash(stored)
