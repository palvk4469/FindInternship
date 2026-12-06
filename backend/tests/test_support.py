from httpx import AsyncClient

from app.config import get_settings
from app.services.mail import MemoryTransport
from tests.conftest import PASSWORD, signup_verified


async def test_support_channels_and_logging(
    client: AsyncClient, outbox: MemoryTransport, monkeypatch: object
) -> None:
    empty = (await client.get("/api/support")).json()
    assert empty["counts"]["total_supporters"] == 0
    assert empty["wall"] == []
    assert empty["my_kinds"] == []

    assert (await client.post("/api/support", json={"kind": "github_star"})).status_code == 401

    monkeypatch.setenv("SUPPORT_GITHUB_SPONSORS_URL", "https://github.com/sponsors/findintern")  # type: ignore[attr-defined]
    monkeypatch.setenv("SUPPORT_RAZORPAY_URL", "javascript:alert(1)")  # type: ignore[attr-defined]
    monkeypatch.setenv("SUPPORT_BUYMEACOFFEE_URL", "https://buymeacoffee.com/findintern")  # type: ignore[attr-defined]
    get_settings.cache_clear()
    try:
        configured = (await client.get("/api/support")).json()
        assert (
            configured["channels"]["github_sponsors_url"]
            == "https://github.com/sponsors/findintern"
        )
        assert configured["channels"]["razorpay_url"] == ""
        assert configured["channels"]["buymeacoffee_url"] == "https://buymeacoffee.com/findintern"
        assert "upi_id" not in configured["channels"]
    finally:
        get_settings.cache_clear()

    await signup_verified(client, outbox, "supporter@example.com")
    await client.put("/api/profile", json={"full_name": "Asha Verma"})

    star = await client.post(
        "/api/support",
        json={"kind": "github_star", "milestone": "Got interviews", "note": "Starred the repo!"},
    )
    assert star.status_code == 201
    star_body = star.json()
    assert star_body["supporter_name"] == "A student"  # no name typed: the wall stays anonymous
    assert star_body["is_mine"] is True

    # Non-tip actions deduplicate per user + kind.
    await client.post(
        "/api/support",
        json={"kind": "github_star", "note": "Updated note after landing offer!"},
    )
    tip = await client.post(
        "/api/support",
        json={
            "kind": "tip",
            "channel": "razorpay",
            "purpose": "ai_credits",
            "amount_inr": 299,
            "milestone": "Landed internship",
            "note": "To help cover shared AI keys and hosting after getting my offer!",
        },
    )
    assert tip.status_code == 201
    assert tip.json()["purpose"] == "ai_credits"
    tip_id = tip.json()["id"]

    summary = (await client.get("/api/support")).json()
    assert summary["counts"] == {
        "total_supporters": 1,
        "stars_logged": 1,
        "shares_logged": 0,
        "tips_logged": 1,
    }
    assert summary["my_kinds"] == ["github_star", "tip"]
    assert len(summary["wall"]) == 2

    assert summary["wall"][0]["amount_inr"] == 299  # the student sees their own amount

    # Strangers see the wall, never a self-reported amount.
    client.cookies.clear()
    public = (await client.get("/api/support")).json()
    assert len(public["wall"]) == 2 and all(r["amount_inr"] is None for r in public["wall"])
    assert public["my_kinds"] == [] and not any(r["is_mine"] for r in public["wall"])
    login = {"email": "supporter@example.com", "password": PASSWORD}
    assert (await client.post("/api/auth/login", json=login)).status_code == 200

    assert (await client.delete(f"/api/support/{tip_id}")).status_code == 200
    assert (await client.delete(f"/api/support/{tip_id}")).status_code == 404


async def test_support_rows_go_with_the_account(
    client: AsyncClient, outbox: MemoryTransport
) -> None:
    await signup_verified(client, outbox, "gone@example.com")
    await client.post("/api/support", json={"kind": "shared", "supporter_name": "Ravi"})
    export = (await client.get("/api/account/export")).json()
    assert [a["supporter_name"] for a in export["support"]] == ["Ravi"]
    resp = await client.request("DELETE", "/api/account", json={"password": PASSWORD})
    assert resp.status_code in (200, 204)
    assert (await client.get("/api/support")).json()["wall"] == []
