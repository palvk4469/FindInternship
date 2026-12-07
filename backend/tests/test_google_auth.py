from urllib.parse import parse_qs, urlparse

from httpx import AsyncClient
from pytest import MonkeyPatch

from app.api import auth as auth_api
from app.config import get_settings
from app.services.mail import MemoryTransport
from tests.conftest import signup_verified


def _enable_google(monkeypatch: MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "test-client-id.apps.googleusercontent.com")
    monkeypatch.setattr(settings, "google_client_secret", "test-client-secret")


async def test_google_providers_flag_and_disabled_404(client: AsyncClient) -> None:
    res = await client.get("/api/auth/providers")
    assert res.status_code == 200
    assert res.json() == {"google": False}

    start = await client.get("/api/auth/google/start", follow_redirects=False)
    assert start.status_code == 404

    cb = await client.get("/api/auth/google/callback", follow_redirects=False)
    assert cb.status_code == 404


async def test_google_oauth_signup_login_and_csrf_protection(
    client: AsyncClient, monkeypatch: MonkeyPatch
) -> None:
    _enable_google(monkeypatch)
    assert (await client.get("/api/auth/providers")).json() == {"google": True}

    start = await client.get("/api/auth/google/start?next=//evil.example", follow_redirects=False)
    assert start.status_code == 302
    location = start.headers["location"]
    assert location.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    params = parse_qs(urlparse(location).query)
    assert params["client_id"] == ["test-client-id.apps.googleusercontent.com"]
    assert params["redirect_uri"] == ["http://localhost:3000/api/auth/google/callback"]
    state = params["state"][0]

    # CSRF check: wrong or missing state rejects cleanly without calling Google (and clears cookie).
    tampered = await client.get(
        "/api/auth/google/callback?code=abc&state=tampered", follow_redirects=False
    )
    assert tampered.status_code == 302
    assert tampered.headers["location"].startswith("/login?error=")

    # Fresh Google OAuth flow after the tampered attempt.
    start2 = await client.get("/api/auth/google/start?next=//evil.example", follow_redirects=False)
    state = parse_qs(urlparse(start2.headers["location"]).query)["state"][0]

    async def fake_exchange(code: str, redirect_uri: str) -> dict[str, str]:
        assert code == "valid-code"
        assert redirect_uri == "http://localhost:3000/api/auth/google/callback"
        return {"access_token": "tok-123"}

    async def fake_userinfo(access_token: str) -> dict[str, object]:
        assert access_token == "tok-123"
        return {
            "email": "Student.One@Gmail.com",
            "email_verified": True,
            "name": "Priya Sharma",
        }

    monkeypatch.setattr(auth_api, "_exchange_google_code", fake_exchange)
    monkeypatch.setattr(auth_api, "_fetch_google_userinfo", fake_userinfo)

    cb = await client.get(
        f"/api/auth/google/callback?code=valid-code&state={state}", follow_redirects=False
    )
    assert cb.status_code == 302
    # New account has incomplete onboarding, and unsafe //evil.example next was sanitized.
    assert cb.headers["location"] == "/onboarding"

    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "student.one@gmail.com"
    assert me.json()["verified"] is True
    assert me.json()["is_admin"] is True  # first verified account

    profile = await client.get("/api/profile")
    assert profile.status_code == 200
    assert profile.json()["full_name"] == "Priya Sharma"

    # Password login on an OAuth-only account fails safely (no crash, timing-equalized).
    await client.post("/api/auth/logout")
    bad_pw = await client.post(
        "/api/auth/login",
        json={"email": "student.one@gmail.com", "password": "any-password-123"},
    )
    assert bad_pw.status_code == 401


async def test_google_oauth_domain_and_unverified_checks(
    client: AsyncClient, outbox: MemoryTransport, monkeypatch: MonkeyPatch
) -> None:
    _enable_google(monkeypatch)
    settings = get_settings()
    monkeypatch.setattr(settings, "allowed_email_domains", ["example.edu"])

    start = await client.get("/api/auth/google/start", follow_redirects=False)
    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]

    async def fake_exchange(code: str, redirect_uri: str) -> dict[str, str]:
        return {"access_token": "tok"}

    async def unverified_user(access_token: str) -> dict[str, object]:
        return {"email": "a@example.edu", "email_verified": False}

    monkeypatch.setattr(auth_api, "_exchange_google_code", fake_exchange)
    monkeypatch.setattr(auth_api, "_fetch_google_userinfo", unverified_user)

    res = await client.get(
        f"/api/auth/google/callback?code=x&state={state}", follow_redirects=False
    )
    assert res.status_code == 302
    assert "verified" in res.headers["location"]

    async def wrong_domain_user(access_token: str) -> dict[str, object]:
        return {"email": "intruder@gmail.com", "email_verified": True}

    start2 = await client.get("/api/auth/google/start", follow_redirects=False)
    state2 = parse_qs(urlparse(start2.headers["location"]).query)["state"][0]
    monkeypatch.setattr(auth_api, "_fetch_google_userinfo", wrong_domain_user)
    res2 = await client.get(
        f"/api/auth/google/callback?code=x&state={state2}", follow_redirects=False
    )
    assert res2.status_code == 302
    assert "example.edu" in res2.headers["location"]

    # Existing verified account signs in even when SIGNUPS_OPEN=false.
    monkeypatch.setattr(settings, "allowed_email_domains", [])
    await signup_verified(client, outbox, "existing@example.com")
    await client.post("/api/auth/logout")
    monkeypatch.setattr(settings, "signups_open", False)

    start3 = await client.get("/api/auth/google/start", follow_redirects=False)
    state3 = parse_qs(urlparse(start3.headers["location"]).query)["state"][0]

    async def existing_user(access_token: str) -> dict[str, object]:
        return {"email": "existing@example.com", "email_verified": True, "name": "Existing"}

    monkeypatch.setattr(auth_api, "_fetch_google_userinfo", existing_user)
    res3 = await client.get(
        f"/api/auth/google/callback?code=x&state={state3}", follow_redirects=False
    )
    assert res3.status_code == 302
    assert (await client.get("/api/auth/me")).status_code == 200


async def test_google_takes_over_an_unverified_signup_without_its_password(
    client: AsyncClient, outbox: MemoryTransport, monkeypatch: MonkeyPatch
) -> None:
    """Someone starts a sign-up with the victim's address and their own password, then the
    victim signs in with Google: the stranger's password must stop working."""
    _enable_google(monkeypatch)
    attacker_pw = "attacker-chosen-pw-1"
    await client.post(
        "/api/auth/signup", json={"email": "victim@gmail.com", "password": attacker_pw}
    )
    start = await client.get("/api/auth/google/start", follow_redirects=False)
    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]

    async def fake_exchange(code: str, redirect_uri: str) -> dict[str, str]:
        return {"access_token": "tok"}

    async def victim(access_token: str) -> dict[str, object]:
        return {"email": "victim@gmail.com", "email_verified": True, "name": "Victim"}

    monkeypatch.setattr(auth_api, "_exchange_google_code", fake_exchange)
    monkeypatch.setattr(auth_api, "_fetch_google_userinfo", victim)
    cb = await client.get(f"/api/auth/google/callback?code=c&state={state}", follow_redirects=False)
    assert cb.status_code == 302
    await client.post("/api/auth/logout")
    resp = await client.post(
        "/api/auth/login", json={"email": "victim@gmail.com", "password": attacker_pw}
    )
    assert resp.status_code == 401


def test_next_path_rejects_offsite_and_control_characters() -> None:
    for bad in ["//evil.com", "/\t/evil.com", "/\n/evil.com", "/\\evil", "https://e.com", "/x\n"]:
        assert auth_api._safe_next(bad) == "/dashboard", bad
    assert auth_api._safe_next("/matches?page=2") == "/matches?page=2"


async def test_google_returning_student_skips_onboarding(
    client: AsyncClient, monkeypatch: MonkeyPatch
) -> None:
    """Email and an AI key are optional: a student who has set what they want goes straight in."""
    _enable_google(monkeypatch)

    async def fake_exchange(code: str, redirect_uri: str) -> dict[str, str]:
        return {"access_token": "tok"}

    async def userinfo(access_token: str) -> dict[str, object]:
        return {"email": "returning@gmail.com", "email_verified": True, "name": "R"}

    monkeypatch.setattr(auth_api, "_exchange_google_code", fake_exchange)
    monkeypatch.setattr(auth_api, "_fetch_google_userinfo", userinfo)

    async def sign_in() -> str:
        start = await client.get("/api/auth/google/start", follow_redirects=False)
        state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
        cb = await client.get(
            f"/api/auth/google/callback?code=c&state={state}", follow_redirects=False
        )
        return str(cb.headers["location"])

    assert await sign_in() == "/onboarding"
    prefs = (await client.get("/api/preferences")).json()
    prefs["roles"] = ["Backend Developer Intern"]
    assert (await client.put("/api/preferences", json=prefs)).status_code == 200
    await client.post("/api/auth/logout")
    assert await sign_in() == "/dashboard"
