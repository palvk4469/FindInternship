import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from app.deps import SessionDep, VerifiedUser
from app.models import Application, ApplicationEvent, Job, Match, SavedAnswer, User
from app.ratelimit import limit
from app.schemas.applications import (
    ActionPreview,
    AnswersUpdate,
    ApplicationDetail,
    ApplicationOut,
    ApplicationPage,
    ApplyRequest,
    EventOut,
    MarkRequest,
    ResultRequest,
    SavedAnswerOut,
    SendRequest,
    TokenRequest,
)
from app.schemas.auth import Message
from app.schemas.jobs import JobOut
from app.security import decode_signed_token
from app.services.applying.forms import save_answers
from app.services.applying.service import ApplyError, prepare, schedule, send_check
from app.services.applying.state import InvalidTransition, transition
from app.services.resume.render import RenderError
from app.storage import resolve
from app.workers.queue import enqueue

router = APIRouter(tags=["applications"])

GROUPS: dict[str, tuple[str, ...]] = {
    "needs_action": ("needs_action", "ready"),
    "in_progress": ("preparing", "queued", "submitting"),
    "sent": ("submitted", "replied"),
    "closed": ("skipped", "failed", "withdrawn"),
}


def _out(app: Application, job: Job, warnings: list[str] | None = None) -> ApplicationOut:
    return ApplicationOut(
        id=app.id, status=app.status, channel=app.channel, auto=app.auto,
        to_address=app.to_address, subject=app.subject, body=app.body,
        action_reason=app.action_reason, scheduled_at=app.scheduled_at,
        submitted_at=app.submitted_at, replied_at=app.replied_at, reply_kind=app.reply_kind,
        result=app.result, result_at=app.result_at,
        error=app.error, created_at=app.created_at,
        updated_at=app.updated_at, match_id=app.match_id, job=JobOut.model_validate(job),
        form_url=app.form_url, form_plan=app.form_plan, student_submits=app.student_submits,
        has_screenshot=bool(app.screenshot_path), has_resume=bool(app.attachment_path),
        warnings=warnings or [],
    )  # fmt: skip


async def _owned(session: SessionDep, user: User, app_id: uuid.UUID) -> tuple[Application, Job]:
    app = await session.get(Application, app_id)
    if app is None or app.user_id != user.id:
        raise HTTPException(404, "Application not found")
    job = await session.get(Job, app.job_id)
    assert job is not None
    return app, job


async def _warnings(session: SessionDep, app: Application, job: Job) -> list[str]:
    warnings = []
    if "free_email_recruiter" in job.flags:
        warnings.append("The recruiter uses a personal email address. Check the company is real.")
    if app.channel == "email" and app.status == "ready":
        check = await send_check(session, app, datetime.now(UTC))
        if not check.ok:
            warnings.append(check.message)
    return warnings


@router.post(
    "/applications",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit("apply", per_user=(60, 3600)))],
)
async def create_application(
    body: ApplyRequest, user: VerifiedUser, session: SessionDep
) -> ApplicationOut:
    match = await session.get(Match, body.match_id)
    if match is None or match.user_id != user.id:
        raise HTTPException(404, "Match not found")
    try:
        app = await prepare(session, user, match)
    except ApplyError as exc:
        raise HTTPException(409 if exc.code == "duplicate" else 400, str(exc)) from None
    except RenderError as exc:
        raise HTTPException(500, str(exc)) from None
    job = await session.get(Job, app.job_id)
    assert job is not None
    await session.commit()
    # The cover letter and tailored resume are written in the worker, so the tap answers at once.
    job_name = "analyze_application" if app.channel == "form" else "prepare_application"
    await enqueue(job_name, str(app.id))
    await session.refresh(app)
    return _out(app, job, await _warnings(session, app, job))


@router.get("/applications")
async def list_applications(
    user: VerifiedUser,
    session: SessionDep,
    group: Literal["needs_action", "in_progress", "sent", "closed", "all"] = "all",
) -> ApplicationPage:
    stmt = (
        select(Application, Job).join(Job, Job.id == Application.job_id)
        .where(Application.user_id == user.id)
    )  # fmt: skip
    if group != "all":
        stmt = stmt.where(Application.status.in_(GROUPS[group]))
    rows = (await session.execute(stmt.order_by(Application.updated_at.desc()).limit(200))).all()
    by_status = dict(
        (
            await session.execute(
                select(Application.status, func.count())
                .where(Application.user_id == user.id).group_by(Application.status)
            )
        ).all()
    )  # fmt: skip
    counts = {g: sum(by_status.get(s, 0) for s in statuses) for g, statuses in GROUPS.items()}
    return ApplicationPage(items=[_out(a, j) for a, j in rows], total=len(rows), counts=counts)


@router.get("/applications/{app_id}")
async def get_application(
    app_id: uuid.UUID, user: VerifiedUser, session: SessionDep
) -> ApplicationDetail:
    app, job = await _owned(session, user, app_id)
    events = await session.scalars(
        select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)
        .order_by(ApplicationEvent.at)
    )  # fmt: skip
    base = _out(app, job, await _warnings(session, app, job))
    return ApplicationDetail(
        **base.model_dump(), events=[EventOut.model_validate(e) for e in events]
    )


@router.post("/applications/{app_id}/send")
async def send_application(
    app_id: uuid.UUID, body: SendRequest, user: VerifiedUser, session: SessionDep
) -> ApplicationOut:
    """Approve an email application. It goes out within a few minutes (spaced from others)."""
    app, job = await _owned(session, user, app_id)
    if app.channel == "handoff" or app.student_submits:
        raise HTTPException(400, "You submit this one yourself on the job's site.")
    if app.channel == "form" and _has_open_questions(app):
        raise HTTPException(409, "Answer the remaining questions first.")
    if app.status not in ("ready", "needs_action", "failed"):
        raise HTTPException(409, f"This application is already {app.status.replace('_', ' ')}.")
    if body.subject is not None:
        app.subject = body.subject.strip()
    if body.body is not None:
        app.body = body.body.strip()
    now = datetime.now(UTC)
    check = await send_check(session, app, now, override_cooldown=body.override_cooldown)
    if not check.ok:
        await session.commit()  # keep edits
        raise HTTPException(409, check.message)
    await schedule(session, app, now)
    app.attempts, app.error = 0, ""
    transition(session, app, "queued", actor="student", note="Approved for sending.")
    await session.commit()
    await session.refresh(app)
    return _out(app, job)


def _has_open_questions(app: Application) -> bool:
    return any(i["status"] == "needs_answer" for i in app.form_plan)


@router.put("/applications/{app_id}/answers")
async def update_answers(
    app_id: uuid.UUID, body: AnswersUpdate, user: VerifiedUser, session: SessionDep
) -> ApplicationOut:
    """Answers the student typed for form questions; remembered for future forms."""
    app, job = await _owned(session, user, app_id)
    if app.channel != "form":
        raise HTTPException(400, "This application has no form questions.")
    if app.status not in ("ready", "needs_action"):
        raise HTTPException(409, f"This application is already {app.status.replace('_', ' ')}.")
    try:
        await save_answers(session, app, body.answers, remember=body.remember)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    await session.commit()
    await session.refresh(app)
    return _out(app, job)


@router.post("/applications/{app_id}/refresh-form", status_code=status.HTTP_202_ACCEPTED)
async def refresh_form(app_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> Message:
    """Read the form again (it changed, or the student wants a fresh start)."""
    app, _ = await _owned(session, user, app_id)
    if app.channel != "form" or app.status not in ("ready", "needs_action", "failed"):
        raise HTTPException(409, "This application can't be re-read now.")
    transition(session, app, "preparing", actor="student", note="Reading the form again.")
    await session.commit()
    await enqueue("analyze_application", str(app.id))
    return Message(message="Reading the form again…")


@router.get("/applications/{app_id}/screenshot")
async def screenshot(app_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> FileResponse:
    app, _ = await _owned(session, user, app_id)
    path = resolve(user.id, app.screenshot_path) if app.screenshot_path else None
    if path is None or not path.exists():
        raise HTTPException(404, "No screenshot")
    return FileResponse(path, media_type="image/png")


@router.get("/applications/{app_id}/resume")
async def sent_resume(app_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> FileResponse:
    """The resume PDF this application carries: for a sent one, exactly the file that went out."""
    app, _ = await _owned(session, user, app_id)
    path = resolve(user.id, app.attachment_path) if app.attachment_path else None
    if path is None or not path.exists():
        raise HTTPException(404, "No resume attached to this application")
    return FileResponse(path, media_type="application/pdf", filename="Resume.pdf",
                        content_disposition_type="inline")  # fmt: skip


@router.get("/answers")
async def list_answers(user: VerifiedUser, session: SessionDep) -> list[SavedAnswerOut]:
    rows = await session.scalars(
        select(SavedAnswer).where(SavedAnswer.user_id == user.id).order_by(SavedAnswer.question)
    )
    return [SavedAnswerOut.model_validate(r) for r in rows]


@router.delete("/answers/{answer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_answer(answer_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> None:
    row = await session.get(SavedAnswer, answer_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(404, "Answer not found")
    await session.delete(row)
    await session.commit()


_MARK = {
    "applied": ("submitted", "Marked as applied."),
    "skip": ("skipped", "Skipped."),
    "withdraw": ("withdrawn", "Withdrawn."),
}


async def _mark(session: SessionDep, app: Application, action: str, note: str) -> None:
    if action == "reopen":
        target = "ready" if app.channel == "email" else "needs_action"
        if target == "needs_action":
            app.action_reason = "Reopened. Apply on the job's site when you're ready."
        transition(session, app, target, actor="student", note=note or "Reopened.")
        return
    target, default_note = _MARK[action]
    if action == "applied" and app.status == "queued":
        raise InvalidTransition("It's queued to send; skip it first if you applied yourself.")
    transition(session, app, target, actor="student", note=note or default_note)


@router.post("/applications/{app_id}/mark")
async def mark_application(
    app_id: uuid.UUID, body: MarkRequest, user: VerifiedUser, session: SessionDep
) -> ApplicationOut:
    app, job = await _owned(session, user, app_id)
    try:
        await _mark(session, app, body.action, body.note)
    except InvalidTransition as exc:
        raise HTTPException(409, str(exc)) from None
    await session.commit()
    await session.refresh(app)
    return _out(app, job)


@router.put("/applications/{app_id}/result")
async def set_result(
    app_id: uuid.UUID, body: ResultRequest, user: VerifiedUser, session: SessionDep
) -> ApplicationOut:
    """What came of an application: an interview, an offer, accepted, or a rejection."""
    app, job = await _owned(session, user, app_id)
    if body.result and app.status not in ("submitted", "replied"):
        raise HTTPException(409, "Mark it as applied first.")
    if body.result != app.result:
        app.result = body.result
        app.result_at = datetime.now(UTC) if body.result else None
        note = f"Result: {body.result}." if body.result else "Result cleared."
        session.add(ApplicationEvent(application_id=app.id, from_status=app.status,
                                     to_status=app.status, actor="student", note=note,
                                     data={"result": body.result}))  # fmt: skip
    await session.commit()
    await session.refresh(app)
    return _out(app, job)


async def _from_token(session: SessionDep, token: str) -> tuple[Application, Job, str]:
    data = decode_signed_token(token, "app_action")
    if not data or data.get("do") not in ("applied", "skip"):
        raise HTTPException(400, "This link is invalid or has expired. Open FindIntern instead.")
    try:
        app = await session.get(Application, uuid.UUID(str(data["a"])))
    except ValueError:
        app = None
    if app is None or str(app.user_id) != data.get("u"):
        raise HTTPException(404, "This application no longer exists.")
    job = await session.get(Job, app.job_id)
    assert job is not None
    return app, job, str(data["do"])


@router.post("/actions/preview", dependencies=[Depends(limit("action", per_ip=(60, 3600)))])
async def preview_action(body: TokenRequest, session: SessionDep) -> ActionPreview:
    """Email links land on a confirmation page; nothing changes until the student confirms."""
    app, job, action = await _from_token(session, body.token)
    return ActionPreview(action=action, role=job.role, company=job.company, status=app.status)


@router.post("/actions/confirm", dependencies=[Depends(limit("action", per_ip=(60, 3600)))])
async def confirm_action(body: TokenRequest, session: SessionDep) -> Message:
    app, job, action = await _from_token(session, body.token)
    done = {"applied": "submitted", "skip": "skipped"}[action]
    if app.status == done:
        return Message(message="Already done. Thanks!")
    try:
        await _mark(session, app, action, "From the email link.")
    except InvalidTransition as exc:
        raise HTTPException(409, str(exc)) from None
    await session.commit()
    label = "marked as applied" if action == "applied" else "skipped"
    return Message(message=f"{job.role} at {job.company}: {label}.")
