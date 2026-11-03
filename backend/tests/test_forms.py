import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.appliers.browser import FormUnavailable, browser, check_url, open_form
from app.appliers.form_reader import read_form
from app.db import SessionLocal
from app.models import Application, SavedAnswer
from app.services.applying.dispatch import dispatch_due
from app.services.applying.forms import analyze
from app.services.mail import MemoryTransport
from app.storage import resolve
from tests import mock_board
from tests.matching_helpers import make_job
from tests.test_applications import add_jobs, match_ids, setup

pytest.importorskip("playwright")


@pytest.fixture(scope="module")
def board() -> Iterator[mock_board.Server]:
    with mock_board.Server() as server:
        yield server


@pytest.fixture(autouse=True)
def _reset_board() -> None:
    mock_board.submissions.clear()
    mock_board.visits.clear()


async def test_reader_understands_forms(board: mock_board.Server) -> None:
    async with browser() as b:
        page = await open_form(b, board.url("/acme/questions"))
        scan = await read_form(page)
    fields = {f.label: f for f in scan.fields}
    assert not scan.captcha and not scan.login_required
    assert fields["Resume/CV"].kind == "file" and fields["Resume/CV"].required
    assert fields["Full name"].required and fields["Email"].kind == "email"
    assert fields["Degree"].options == ["Bachelor's degree", "Master's degree"]
    duration = fields["What is the duration of internship you are available for?"]
    assert duration.kind == "radio" and duration.options == ["3 Months", "6 Months"]
    assert fields["Why do you want to join Acme?"].kind == "textarea"
    assert fields["I agree to the privacy policy"].kind == "checkbox"


async def _form_app(client: AsyncClient, url: str, role: str = "Backend Developer Intern") -> str:
    user = await setup(client, prefs={"max_duration_months": 6})
    await client.put("/api/profile", json={"full_name": "Asha Verma", "phone": "+91 98765 43210",
                                          "links": {"linkedin": "https://linkedin.com/in/asha"}})  # fmt: skip
    await add_jobs(make_job(role=role, apply_kind="ats_form", apply_url=url, external_id=url))
    mid = (await match_ids(user))[role]
    app = (await client.post("/api/applications", json={"match_id": mid})).json()
    assert app["channel"] == "form" and app["status"] == "preparing", app
    async with SessionLocal() as s:
        await analyze(s, uuid.UUID(app["id"]))
    return str(app["id"])


async def _dispatch() -> dict[str, int]:
    async with SessionLocal() as s:
        return await dispatch_due(s, datetime.now(UTC) + timedelta(hours=1))


async def test_fill_review_and_submit(board: mock_board.Server, user_client: AsyncClient) -> None:
    app_id = await _form_app(user_client, board.url("/acme/simple"))
    app = (await user_client.get(f"/api/applications/{app_id}")).json()
    plan = {i["label"]: i for i in app["form_plan"]}
    assert plan["Full name"]["value"] == "Asha Verma" and plan["Full name"]["source"] == "profile"
    assert plan["Degree"]["value"] == "Bachelor's degree"
    assert plan["What is the duration of internship you are available for?"]["value"] == "6 Months"
    assert plan["Resume/CV"]["source"] == "resume"
    consent = plan["I agree to the privacy policy"]
    assert (
        consent["status"] == "needs_answer" and "Only you" in consent["note"]
    )  # never ticked for you
    assert app["status"] == "needs_action" and "1 question" in app["action_reason"]
    assert (await user_client.post(f"/api/applications/{app_id}/send", json={})).status_code == 409

    app = (await user_client.put(f"/api/applications/{app_id}/answers", json={
        "answers": {consent["key"]: "I agree to the privacy policy"}})).json()  # fmt: skip
    assert app["status"] == "ready"
    assert (await user_client.post(f"/api/applications/{app_id}/send", json={})).json()[
        "status"
    ] == "queued"
    assert await _dispatch() == {"confirmed": 1}

    [sub] = mock_board.submissions
    assert sub["name"] == "Asha Verma" and sub["degree"] == "Bachelor's degree"
    assert sub["duration"] == "6" and sub["consent"] == "yes"
    assert (
        sub["resume"].endswith(".pdf") and sub["urls[LinkedIn]"] == "https://linkedin.com/in/asha"
    )
    detail = (await user_client.get(f"/api/applications/{app_id}")).json()
    assert detail["status"] == "submitted" and detail["has_screenshot"]
    assert [e["to_status"] for e in detail["events"]][-2:] == ["submitting", "submitted"]
    shot = await user_client.get(f"/api/applications/{app_id}/screenshot")
    assert shot.status_code == 200 and shot.content.startswith(b"\x89PNG")

    # The consent answer is remembered for the next form.
    async with SessionLocal() as s:
        saved = list(await s.scalars(select(SavedAnswer)))
        assert [a.question_key for a in saved] == ["i agree to the privacy policy"]


async def test_remembered_answers_and_ai_free_text(
    board: mock_board.Server, user_client: AsyncClient
) -> None:
    async with SessionLocal() as s:
        user_id = (await user_client.get("/api/auth/me")).json()["id"]
        s.add(SavedAnswer(user_id=uuid.UUID(user_id), question_key="i agree to the privacy policy",
                          question="I agree to the privacy policy", answer="Yes"))  # fmt: skip
        s.add(SavedAnswer(user_id=uuid.UUID(user_id), question_key="are you authorized to work in india",
                          question="Are you authorized to work in India?", answer="Yes"))  # fmt: skip
        await s.commit()
    app_id = await _form_app(user_client, board.url("/acme/questions"))
    app = (await user_client.get(f"/api/applications/{app_id}")).json()
    plan = {i["label"]: i for i in app["form_plan"]}
    assert plan["I agree to the privacy policy"]["source"] == "saved"
    assert plan["Are you authorized to work in India?"]["value"] == "Yes"
    assert plan["Gender"]["value"] == "Prefer not to say" and plan["Gender"]["source"] == "default"
    # No AI key in tests: the free-text question is left for the student.
    assert plan["Why do you want to join Acme?"]["status"] == "needs_answer"


async def test_bot_protected_form_is_left_to_the_student(
    board: mock_board.Server, user_client: AsyncClient, outbox: MemoryTransport
) -> None:
    app_id = await _form_app(user_client, board.url("/acme/captcha"))
    app = (await user_client.get(f"/api/applications/{app_id}")).json()
    assert app["student_submits"] and app["status"] == "needs_action"
    assert "protected against bots" in app["action_reason"]
    assert app["form_plan"]  # the answers are still prepared for copy-paste
    assert outbox.outbox[-1]["Subject"].startswith("Ready to apply")
    assert (await user_client.post(f"/api/applications/{app_id}/send", json={})).status_code == 400
    assert not mock_board.submissions


async def test_rejected_submission_is_not_retried(
    board: mock_board.Server, user_client: AsyncClient
) -> None:
    app_id = await _form_app(user_client, board.url("/acme/reject"))
    app = (await user_client.get(f"/api/applications/{app_id}")).json()
    consent = next(i for i in app["form_plan"] if "privacy" in i["label"])
    await user_client.put(
        f"/api/applications/{app_id}/answers", json={"answers": {consent["key"]: "yes"}}
    )
    await user_client.post(f"/api/applications/{app_id}/send", json={})
    assert await _dispatch() == {"errors": 1}
    detail = (await user_client.get(f"/api/applications/{app_id}")).json()
    assert detail["status"] == "needs_action" and "university email" in detail["action_reason"]
    assert await _dispatch() == {}  # never resubmitted on its own


async def test_form_that_changed_is_sent_back_for_review(
    board: mock_board.Server, user_client: AsyncClient
) -> None:
    app_id = await _form_app(user_client, board.url("/acme/changing"))
    app = (await user_client.get(f"/api/applications/{app_id}")).json()
    consent = next(i for i in app["form_plan"] if "privacy" in i["label"])
    await user_client.put(
        f"/api/applications/{app_id}/answers", json={"answers": {consent["key"]: "yes"}}
    )
    await user_client.post(f"/api/applications/{app_id}/send", json={})
    assert await _dispatch() == {"changed": 1}
    detail = (await user_client.get(f"/api/applications/{app_id}")).json()
    assert "Notice period" in detail["action_reason"] and not mock_board.submissions


async def test_login_wall_becomes_a_handoff(
    board: mock_board.Server, user_client: AsyncClient
) -> None:
    app_id = await _form_app(user_client, board.url("/acme/login"))
    async with SessionLocal() as s:
        app = await s.get(Application, uuid.UUID(app_id))
        assert app is not None and app.channel == "handoff" and "log in" in app.action_reason


async def test_browser_only_opens_allowed_public_hosts() -> None:
    for url in ("http://169.254.169.254/latest/meta-data", "https://evil.example/apply",
                "http://jobs.lever.co/x/1/apply", "https://localhost/apply"):  # fmt: skip
        with pytest.raises(FormUnavailable):
            await check_url(url)
    await check_url("https://jobs.lever.co/acme/1/apply")  # resolves to a public address


def test_submission_files_are_scoped() -> None:
    with pytest.raises(ValueError):
        resolve(uuid.uuid4(), "../../etc/passwd")
