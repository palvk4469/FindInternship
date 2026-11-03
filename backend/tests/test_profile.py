from httpx import AsyncClient


async def test_requires_login(client: AsyncClient) -> None:
    assert (await client.get("/api/profile")).status_code == 401


async def test_profile_roundtrip(user_client: AsyncClient) -> None:
    body = {
        "full_name": "Asha Verma",
        "phone": "+91 98765 43210",
        "location": "Pune",
        "links": {"github": "https://github.com/asha"},
        "expected_stipend": 15000,
    }
    resp = await user_client.put("/api/profile", json=body)
    assert resp.status_code == 200
    out = (await user_client.get("/api/profile")).json()
    assert out["full_name"] == "Asha Verma" and out["links"]["github"].endswith("/asha")
    me = (await user_client.get("/api/auth/me")).json()
    assert me["onboarding"]["profile"] is True


async def test_facts_get_ids_and_confirmation(user_client: AsyncClient) -> None:
    facts = {
        "skills": ["Python", "python", " React "],
        "projects": [
            {"name": "Campus Connect", "tech": ["React"], "bullets": [{"text": "Real-time chat"}]}
        ],
    }
    out = (await user_client.put("/api/profile/facts", json={"facts": facts})).json()
    assert out["facts"]["skills"] == ["Python", "React"]
    project = out["facts"]["projects"][0]
    assert project["id"].startswith("prj_") and project["bullets"][0]["id"].startswith("b_")
    assert out["facts_confirmed_at"] is None

    out = (
        await user_client.put("/api/profile/facts", json={"facts": out["facts"], "confirm": True})
    ).json()
    assert out["facts_confirmed_at"] is not None
    # ids are stable across saves
    assert out["facts"]["projects"][0]["id"] == project["id"]

    # Any later edit clears the confirmation.
    out["facts"]["skills"].append("Docker")
    out = (await user_client.put("/api/profile/facts", json={"facts": out["facts"]})).json()
    assert out["facts_confirmed_at"] is None


async def test_facts_reject_unknown_fields(user_client: AsyncClient) -> None:
    resp = await user_client.put("/api/profile/facts", json={"facts": {"hobbies": ["chess"]}})
    assert resp.status_code == 422


async def test_preferences_defaults_and_validation(user_client: AsyncClient) -> None:
    prefs = (await user_client.get("/api/preferences")).json()
    assert prefs["mode"] == "review" and prefs["daily_cap"] == 20
    assert prefs["job_types"] == ["internship"]

    prefs["roles"] = ["Backend Intern", "backend intern", "SDE Intern"]
    resp = await user_client.put("/api/preferences", json=prefs)
    assert resp.status_code == 200 and resp.json()["roles"] == ["Backend Intern", "SDE Intern"]
    assert (await user_client.get("/api/auth/me")).json()["onboarding"]["preferences"] is True

    for bad in (
        {"remote_ok": False, "onsite_ok": False},
        {"daily_cap": 5, "per_source_daily_cap": 10},
        {"daily_cap": 500},
        {"score_threshold": 90, "auto_submit_score": 80},
        {"mode": "spam_everything"},
    ):
        resp = await user_client.put("/api/preferences", json={**prefs, **bad})
        assert resp.status_code == 422, bad
