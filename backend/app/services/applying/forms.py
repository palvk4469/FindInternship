"""Application forms on ATS sites (Greenhouse, Lever, Ashby): read, prepare, and — only on
forms without bot protection, after the student approves — submit."""

import logging
import uuid
from datetime import UTC, datetime

from playwright.async_api import Error as PlaywrightError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.appliers.answers import AnswerContext, ai_answers, apply_ai, build_plan, choice_for
from app.appliers.browser import FormUnavailable, browser, open_form
from app.appliers.form_fill import fill, submit
from app.appliers.form_reader import question_key, read_form
from app.models import Application, Job, Preferences, Profile, SavedAnswer, User, UserSettings
from app.schemas.preferences import PreferencesData
from app.schemas.profile import ProfileFacts
from app.services.applying.notify import send_handoff
from app.services.applying.service import schedule, send_check
from app.services.applying.state import transition
from app.services.llm import for_user, get_llm
from app.storage import resolve, save_bytes

log = logging.getLogger(__name__)

BOT_PROTECTED = (
    "This form is protected against bots, so you submit it yourself. FindIntern has prepared "
    "every answer below: open the form, paste them in, attach your resume and submit."
)


def _missing(plan: list[dict[str, object]]) -> int:
    return sum(1 for i in plan if i["status"] == "needs_answer")


def settle(session: AsyncSession, app: Application, *, actor: str = "system") -> None:
    """Pick the status that matches the plan: ready for the student's approval, or waiting
    for their answers / their own submission."""
    missing = _missing(app.form_plan)
    if app.student_submits:
        reason = BOT_PROTECTED + (
            f" {missing} question(s) still need your answer." if missing else ""
        )
        target = "needs_action"
    elif missing:
        reason = f"Answer {missing} question(s) FindIntern couldn't, then review and submit."
        target = "needs_action"
    else:
        reason, target = "", "ready"
    if app.status != target or app.action_reason != reason:
        app.action_reason = reason
        transition(session, app, target, actor=actor,
                   note=reason or "Form filled in. Review the answers, then submit.")  # fmt: skip


async def _context(session: AsyncSession, app: Application, job: Job) -> AnswerContext:
    profile = await session.get(Profile, app.user_id)
    user = await session.get(User, app.user_id)
    prefs_row = await session.get(Preferences, app.user_id)
    assert profile is not None and user is not None
    saved = {
        s.question_key: s.answer
        for s in await session.scalars(
            select(SavedAnswer).where(SavedAnswer.user_id == app.user_id)
        )
    }
    return AnswerContext(
        profile=profile,
        facts=ProfileFacts.model_validate(profile.facts),
        prefs=PreferencesData.model_validate(prefs_row.data if prefs_row else {}),
        job=job,
        email=user.email,
        cover_letter=app.body,
        saved=saved,
    )


async def _to_handoff(session: AsyncSession, app: Application, job: Job, reason: str) -> None:
    app.channel = "handoff"
    app.action_reason = f"{reason} Apply on the job's site; everything is prepared."
    transition(session, app, "needs_action", note=app.action_reason)
    user = await session.get(User, app.user_id)
    assert user is not None
    await send_handoff(session, user, app, job)


async def analyze(session: AsyncSession, app_id: uuid.UUID) -> Application:
    app = await session.get(Application, app_id)
    assert app is not None
    job = await session.get(Job, app.job_id)
    assert job is not None
    if app.status != "preparing":
        return app
    from app.services.applying.service import draft

    await draft(session, app)  # the resume to upload and the cover letter, if not written yet
    try:
        async with browser() as b:
            page = await open_form(b, app.form_url)
            scan = await read_form(page)
    except FormUnavailable as exc:
        await _to_handoff(session, app, job, str(exc))
        await session.commit()
        return app
    except PlaywrightError as exc:
        log.warning("form read failed for %s: %s", app.form_url, exc)
        await _to_handoff(session, app, job, "FindIntern couldn't load the application form.")
        await session.commit()
        return app
    if scan.login_required or not scan.fields:
        why = "The form needs you to log in." if scan.login_required else "No form was found."
        await _to_handoff(session, app, job, why)
        await session.commit()
        return app

    ctx = await _context(session, app, job)
    plan = build_plan(scan.fields, ctx)
    llm = for_user(get_llm(await session.get(UserSettings, app.user_id)), app.user_id)
    if llm is not None:
        apply_ai(plan, await ai_answers(llm, plan, ctx))
    app.form_plan = [i.to_dict() for i in plan]
    app.student_submits = scan.captcha
    settle(session, app)
    if app.student_submits:
        user = await session.get(User, app.user_id)
        assert user is not None
        await send_handoff(session, user, app, job)
    elif (
        app.auto
        and app.status == "ready"
        and all(i["source"] not in ("ai",) for i in app.form_plan)
    ):
        # Auto mode submits only forms answered entirely from the student's own data.
        check = await send_check(session, app, datetime.now(UTC))
        if check.ok:
            await schedule(session, app, datetime.now(UTC))
            transition(session, app, "queued", note="Auto mode: all answers from your profile.")
    await session.commit()
    return app


async def save_answers(
    session: AsyncSession, app: Application, answers: dict[str, str], *, remember: bool
) -> None:
    plan = [dict(i) for i in app.form_plan]
    for item in plan:
        if item["key"] not in answers:
            continue
        typed = answers[item["key"]].strip()
        value = choice_for(str(item["kind"]), list(item["options"]), typed)
        if value is None:
            raise ValueError(f"“{typed}” isn't one of the choices for “{item['label']}”.")
        item["value"], item["source"] = value, "student"
        item["status"] = "filled" if value else ("needs_answer" if item["required"] else "skipped")
        item["note"] = ""
        if remember and value and item["kind"] != "file":
            key = question_key(str(item["label"]))
            row = await session.scalar(
                select(SavedAnswer).where(SavedAnswer.user_id == app.user_id,
                                          SavedAnswer.question_key == key)
            )  # fmt: skip
            if row is None:
                row = SavedAnswer(user_id=app.user_id, question_key=key)
                session.add(row)
            row.question, row.answer = str(item["label"])[:1000], typed
    app.form_plan = plan
    if app.status in ("ready", "needs_action"):
        settle(session, app, actor="student")


async def submit_form(session: AsyncSession, app: Application, now: datetime) -> str:
    """Called by the dispatcher for a queued form application."""
    job = await session.get(Job, app.job_id)
    assert job is not None
    files = {"resume": resolve(app.user_id, app.attachment_path)} if app.attachment_path else {}
    try:
        async with browser() as b:
            page = await open_form(b, app.form_url)
            scan = await read_form(page)
            if scan.captcha:
                app.student_submits = True
                settle(session, app)
                await session.commit()
                return "bot_protected"
            problems = await fill(page, app.form_plan, files)
            if problems:
                app.action_reason = "The form changed since it was prepared: " + "; ".join(
                    problems[:3]
                )
                transition(session, app, "needs_action", note=app.action_reason)
                await session.commit()
                return "changed"
            app.attempts += 1
            transition(session, app, "submitting", note="Submitting the form")
            await session.commit()  # point of no blind retry
            outcome, detail = await submit(page)
            shot = await page.screenshot(full_page=True)
            app.screenshot_path = save_bytes(app.user_id, "screenshots", f"{app.id}.png", shot)
    except (FormUnavailable, PlaywrightError) as exc:
        if app.status == "submitting":
            app.action_reason = (
                "Something went wrong while submitting. Check the company's site or your email "
                "for a confirmation."
            )
            transition(session, app, "needs_action", note=f"{app.action_reason} ({str(exc)[:200]})")
        else:
            app.action_reason = f"Couldn't open the form: {str(exc)[:200]}"
            transition(session, app, "needs_action", note=app.action_reason)
        await session.commit()
        return "error"
    if outcome == "confirmed":
        transition(session, app, "submitted", note="The form confirmed your application.")
    elif outcome == "errors":
        app.action_reason = f"The form didn't accept the application: {detail}"
        transition(session, app, "needs_action", note=app.action_reason)
    else:
        app.action_reason = (
            "Submitted, but no confirmation appeared. Check your email or the screenshot."
        )
        transition(session, app, "needs_action", note=app.action_reason)
    await session.commit()
    return outcome
