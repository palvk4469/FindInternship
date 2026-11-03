"""Fill a form from a plan and submit it (only for forms without bot protection)."""

import re
from pathlib import Path
from typing import Any

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page

from .form_reader import question_key, read_form

CONFIRMATION = re.compile(
    r"thank(s| you)\b.{0,40}(appl|interest|submission)"
    r"|application (has been |was )?(received|submitted|sent)"
    r"|we(’|')?ve received your application|successfully (submitted|applied)",
    re.I,
)
SUBMIT_BUTTON = re.compile(r"^\s*(submit( application)?|apply( now)?|send application)\s*$", re.I)


async def fill(page: Page, plan: list[dict[str, Any]], files: dict[str, Path]) -> list[str]:
    """Fill every planned answer. Returns problems (missing fields, form changed)."""
    scan = await read_form(page)
    by_key = {f.key: f for f in scan.fields}
    by_question = {question_key(f.label): f.key for f in scan.fields}
    problems: list[str] = []
    planned = set()
    for item in plan:
        value = item.get("value")
        key = item["key"] if item["key"] in by_key else by_question.get(question_key(item["label"]))
        if key:
            planned.add(key)
        if item["status"] not in ("filled", "review") or not value:
            continue
        if key is None:
            problems.append(f"Field not found: {item['label']}")
            continue
        loc = page.locator(f'[data-fi-key="{key}"]')
        kind = by_key[key].kind
        try:
            if kind == "file":
                path = files.get(str(value))
                if path is None or not path.exists():
                    problems.append(f"File missing for {item['label']}")
                    continue
                await loc.first.set_input_files(str(path))
            elif kind == "select":
                await loc.first.select_option(label=str(value))
            elif kind == "combobox":
                await loc.first.click()
                await loc.first.fill(str(value))
                option = page.get_by_role("option", name=str(value), exact=True)
                await (option.first.click() if await option.count() else loc.first.press("Enter"))
            elif kind in ("radio", "checkbox"):
                for part in (
                    [v.strip() for v in str(value).split(";")]
                    if kind == "checkbox"
                    else [str(value)]
                ):
                    box = page.locator(f'[data-fi-key="{key}"][data-fi-option="{part}"]')
                    await box.first.check(force=True)
            else:
                await loc.first.fill(str(value))
        except PlaywrightError as exc:
            problems.append(f"Couldn't fill {item['label']}: {str(exc).splitlines()[0][:120]}")
    for f in scan.fields:
        if f.required and f.key not in planned:
            problems.append(f"New required question: {f.label}")
    return problems


async def submit(page: Page, timeout_ms: int = 20_000) -> tuple[str, str]:
    """Click submit and work out what happened: ("confirmed" | "errors" | "unknown", detail)."""
    buttons = page.get_by_role("button", name=SUBMIT_BUTTON)
    if not await buttons.count():
        buttons = page.locator('input[type="submit"], button[type="submit"]')
    if not await buttons.count():
        return "unknown", "No submit button found."
    start_url = page.url
    await buttons.last.click()
    waited = 0
    while waited < timeout_ms:
        await page.wait_for_timeout(500)
        waited += 500
        text = await page.inner_text("body")
        if CONFIRMATION.search(text) or re.search(r"thank|confirm|success", page.url, re.I):
            return "confirmed", ""
        invalid = page.locator(
            '[aria-invalid="true"]:visible, .error:visible, [role="alert"]:visible'
        )
        if await invalid.count() and page.url == start_url and waited >= 2000:
            messages = [m.strip() for m in await invalid.all_inner_texts() if m.strip()]
            return "errors", "; ".join(messages[:5]) or "The form reported errors."
    return "unknown", "No confirmation appeared after submitting."
