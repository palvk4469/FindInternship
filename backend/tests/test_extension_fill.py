"""Runs the real extension scripts in Chromium against the mock job board."""

import base64
import json
from pathlib import Path

import pytest

from app.appliers.answers import AnswerContext, build_plan
from app.appliers.browser import FORM_HOSTS, browser, open_form
from app.appliers.form_reader import read_form
from app.models import Profile
from app.schemas.preferences import PreferencesData
from tests import mock_board
from tests.conftest import RESUME_LINES, make_pdf
from tests.matching_helpers import FACTS, make_job

EXT = Path(__file__).resolve().parents[2] / "extension"
SERVER_READER = Path(__file__).resolve().parents[1] / "app" / "appliers" / "extract_form.js"
pytest.importorskip("playwright")


def test_extension_uses_the_server_field_reader() -> None:
    server = SERVER_READER.read_text().split("\n", 1)[1].strip()
    ext = (EXT / "extract_form.js").read_text().split("\n", 1)[1].strip()
    assert ext == f"window.__findinternExtract = {server};"


def test_manifest_covers_supported_sites() -> None:
    manifest = json.loads((EXT / "manifest.json").read_text())
    assert manifest["manifest_version"] == 3
    for host in FORM_HOSTS:
        assert f"https://{host}/*" in manifest["host_permissions"]
    assert "tabs" not in manifest["permissions"]  # activeTab only


async def test_fill_script_fills_but_never_submits() -> None:
    with mock_board.Server() as board:
        mock_board.submissions.clear()
        async with browser() as b:
            page = await open_form(b, board.url("/acme/simple"))
            scan = await read_form(page)
            profile = Profile(full_name="Asha Verma", phone="+91 98765 43210", location="Pune",
                              links={"linkedin": "https://linkedin.com/in/asha"}, availability="",
                              work_authorization="", expected_stipend=None)  # fmt: skip
            ctx = AnswerContext(profile, FACTS, PreferencesData(max_duration_months=6),
                                make_job(), "asha@example.com", "Dear team")  # fmt: skip
            plan = [i.to_dict() for i in build_plan(scan.fields, ctx)]
            kit = {
                "items": [
                    i for i in plan if i["status"] in ("filled", "review") and i["kind"] != "file"
                ],
                "open_questions": [i["label"] for i in plan if i["status"] == "needs_answer"],
            }
            await page.reload()  # a fresh page, like the student's own tab
            await page.add_script_tag(content=(EXT / "extract_form.js").read_text())
            await page.add_script_tag(content=(EXT / "fill.js").read_text())
            resume = base64.b64encode(make_pdf(RESUME_LINES)).decode()
            result = await page.evaluate("([k, r]) => window.__findinternFill(k, r)", [kit, resume])

            assert result["resume"] and result["missing"] == []
            assert await page.input_value('[name="name"]') == "Asha Verma"
            assert await page.input_value('[name="email"]') == "asha@example.com"
            assert (
                await page.input_value('[name="urls[LinkedIn]"]') == "https://linkedin.com/in/asha"
            )
            assert (
                await page.locator('select[name="degree"] option:checked').inner_text()
                == "Bachelor's degree"
            )
            assert await page.is_checked('input[name="duration"][value="6"]')
            assert not await page.is_checked('input[name="consent"]')  # only the student agrees
            files = await page.evaluate("document.querySelector('[name=resume]').files.length")
            assert files == 1
        assert mock_board.submissions == []  # nothing was submitted


LETTER_KIT = {
    "channel": "handoff",
    "cover_letter": "Dear Acme Labs,\nI built a Django API used by 300 students.",
    "answers": [
        {"question": "Confirm your availability", "answer": "Yes"},
        {"question": "Describe a project you built with Django", "answer": "A hostel mess app."},
        {"question": "Your portfolio link", "answer": "https://riya.dev"},
    ],
    "items": [],
    "open_questions": [],
}


@pytest.mark.parametrize("form", ["letter", "editor"])
async def test_letter_fill_on_a_job_site_form(form: str) -> None:
    with mock_board.Server() as board:
        mock_board.submissions.clear()
        async with browser() as b:
            page = await open_form(b, board.url(f"/internshala/{form}"))
            await page.add_script_tag(content=(EXT / "extract_form.js").read_text())
            await page.add_script_tag(content=(EXT / "fill.js").read_text())
            result = await page.evaluate(
                "([k]) => window.__findinternFillLetter(k, '')", [LETTER_KIT]
            )

            assert result["letter"] and result["filled"] == 3  # letter, availability, Django
            box = "[name=cover_letter]" if form == "letter" else ".ql-editor"
            text = await (page.input_value(box) if form == "letter" else page.inner_text(box))
            assert text.strip().startswith("Dear Acme Labs") and "300 students" in text
            assert await page.is_checked('input[name="availability"][value="1"]')
            assert await page.input_value("[name=q1]") == "A hostel mess app."
            assert await page.input_value("[name=q3]") == "https://my.site"  # the student's own
            # The employer's question nobody answered yet is left to the student.
            assert result["missing"] == ["Which tool do you use for version control?"]
        assert mock_board.submissions == []  # nothing was submitted


async def test_letter_fill_uses_the_box_the_student_clicked() -> None:
    with mock_board.Server() as board:
        async with browser() as b:
            page = await open_form(b, board.url("/internshala/letter"))
            # A box with no question the filler recognises: the student clicks into it first.
            await page.evaluate(
                "document.querySelector('.form-group p').textContent = 'Anything else?'"
            )
            await page.evaluate("document.querySelector('h4').textContent = 'Message'")
            await page.click("[name=cover_letter]")
            await page.add_script_tag(content=(EXT / "extract_form.js").read_text())
            await page.add_script_tag(content=(EXT / "fill.js").read_text())
            kit = {**LETTER_KIT, "answers": []}
            result = await page.evaluate("([k]) => window.__findinternFillLetter(k, '')", [kit])
            assert result["letter"]
            assert (await page.input_value("[name=cover_letter]")).startswith("Dear Acme Labs")


async def test_quick_fill_keeps_what_the_student_typed() -> None:
    """'Fill my details' on a form FindIntern didn't prepare fills only empty boxes."""
    with mock_board.Server() as board:
        mock_board.submissions.clear()
        async with browser() as b:
            page = await open_form(b, board.url("/acme/simple"))
            await page.add_script_tag(content=(EXT / "extract_form.js").read_text())
            fields = await page.evaluate("window.__findinternExtract().fields")
            profile = Profile(full_name="Asha Verma", phone="+91 98765 43210", location="Pune",
                              links={}, availability="", work_authorization="",
                              expected_stipend=None)  # fmt: skip
            ctx = AnswerContext(
                profile, FACTS, PreferencesData(), make_job(), "asha@example.com", ""
            )
            from app.appliers.form_reader import FormField

            scan = [FormField(f["key"], f["kind"], f["label"], f["required"], f["options"])
                    for f in fields]  # fmt: skip
            items = [
                {"key": i.key, "kind": i.kind, "label": i.label, "value": i.value}
                for i in build_plan(scan, ctx)
                if i.status == "filled" and i.kind != "file"
            ]
            kit = {"items": items, "open_questions": []}
            await page.fill('[name="email"]', "my.own@example.com")
            await page.add_script_tag(content=(EXT / "fill.js").read_text())
            resume = base64.b64encode(make_pdf(RESUME_LINES)).decode()
            result = await page.evaluate(
                "([k, r]) => window.__findinternFill(k, r, true)", [kit, resume]
            )
            assert await page.input_value('[name="email"]') == "my.own@example.com"
            assert await page.input_value('[name="name"]') == "Asha Verma"
            assert result["resume"] and result["filled"] == len(items) - 1  # all but the email
        assert mock_board.submissions == []
