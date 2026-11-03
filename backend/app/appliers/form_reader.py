"""Read an application form's questions in the order a person sees them."""

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page

# Runs in the page. Tags each control with data-fi-key so we can find it again, and works out
# the question text the way a person reads it: <label for>, aria-labelledby, the group's
# legend/heading for radios and checkboxes, wrapping labels, nearby "label" elements.
_EXTRACT_JS = (Path(__file__).parent / "extract_form.js").read_text()


@dataclass
class FormField:
    key: str
    # text, email, tel, url, number, date, textarea, select, combobox, radio, checkbox, file
    kind: str
    label: str
    required: bool
    options: list[str] = field(default_factory=list)
    accept: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FormScan:
    fields: list[FormField]
    captcha: bool
    login_required: bool
    title: str


async def _combobox_options(page: Page, key: str) -> list[str]:
    """React-select style dropdowns only render options when opened. Read only the listbox this
    dropdown controls, so another open dropdown's options aren't picked up."""
    box = page.locator(f'[data-fi-key="{key}"]').first
    try:
        await page.keyboard.press("Escape")
        await page.mouse.click(1, 1)  # close any other open menu
        await box.click(timeout=3000)
        await page.wait_for_timeout(300)
        listbox_id = await box.get_attribute("aria-controls") or await box.get_attribute(
            "aria-owns"
        )
        scope = (
            page.locator(f'[id="{listbox_id}"]')
            if listbox_id
            else page.locator('[role="listbox"]:visible').last
        )
        options = await scope.locator('[role="option"]').all_inner_texts()
        await page.keyboard.press("Escape")
    except PlaywrightError:
        return []
    return [o.strip() for o in options if o.strip()][:300]


async def read_form(page: Page) -> FormScan:
    data = await page.evaluate(_EXTRACT_JS)
    fields: list[FormField] = []
    for raw in data["fields"]:
        label = " ".join(str(raw.get("label") or "").split())
        f = FormField(
            key=raw["key"], kind=raw["kind"], label=label[:300], required=bool(raw["required"]),
            options=[" ".join(o.split()) for o in raw.get("options", []) if o][:300],
            accept=raw.get("accept", ""),
        )  # fmt: skip
        if f.kind == "combobox" and not f.options:
            f.options = await _combobox_options(page, f.key)
        fields.append(f)
    # Greenhouse renders a hidden helper input next to each dropdown; drop label-less twins.
    fields = [f for f in fields if f.label or f.kind == "file" or f.required]
    return FormScan(fields, bool(data["captcha"]), bool(data["login"]), data.get("title", ""))


def question_key(label: str) -> str:
    """Normalised question text, used to remember answers across forms."""
    text = re.sub(r"[^a-z0-9 ]+", " ", label.lower())
    return " ".join(text.split())[:300]
