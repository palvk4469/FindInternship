"""API for the FindIntern browser extension (fills prepared answers into the form the student
has open; the student presses Submit). Authenticated with personal access tokens.

On job sites FindIntern can't submit to (Internshala, company career pages), the extension
fills only the student's own cover letter and saved answers into the form they opened. It reads
nothing from those pages back to FindIntern. Sites whose terms forbid any such tools get no
kit at all."""

import re
import secrets
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.deps import TOKEN_PREFIX, SessionDep, TokenUser, VerifiedUser, hash_token
from app.models import Application, Job, PersonalToken, SavedAnswer
from app.ratelimit import limit
from app.schemas.auth import Message
from app.services.applying.state import InvalidTransition, transition
from app.sources.normalize import normalize_url
from app.storage import resolve

router = APIRouter(tags=["extension"])
MAX_TOKENS = 10
MAX_ANSWERS = 200
# Their terms forbid browser tools on the site, so the extension never fills anything there.
NO_FILL = {"indeed.com": "Indeed", "linkedin.com": "LinkedIn"}
OPEN = ("ready", "needs_action", "preparing")


class TokenIn(BaseModel):
    name: str = Field(default="Browser extension", min_length=1, max_length=100)


class TokenOut(BaseModel):
    id: uuid.UUID
    name: str
    prefix: str
    created_at: datetime
    last_used_at: datetime | None


class NewToken(TokenOut):
    token: str  # shown once


@router.get("/tokens")
async def list_tokens(user: VerifiedUser, session: SessionDep) -> list[TokenOut]:
    rows = await session.scalars(
        select(PersonalToken)
        .where(PersonalToken.user_id == user.id, PersonalToken.revoked_at.is_(None))
        .order_by(PersonalToken.created_at.desc())
    )
    return [TokenOut.model_validate(r, from_attributes=True) for r in rows]


@router.post("/tokens", status_code=status.HTTP_201_CREATED)
async def create_token(body: TokenIn, user: VerifiedUser, session: SessionDep) -> NewToken:
    active = len(await list_tokens(user, session))
    if active >= MAX_TOKENS:
        raise HTTPException(400, f"You can have up to {MAX_TOKENS} tokens. Revoke one first.")
    token = TOKEN_PREFIX + secrets.token_urlsafe(32)
    row = PersonalToken(
        user_id=user.id, name=body.name.strip(), token_hash=hash_token(token),
        prefix=token[:10], created_at=datetime.now(UTC),
    )  # fmt: skip
    session.add(row)
    await session.commit()
    return NewToken(**TokenOut.model_validate(row, from_attributes=True).model_dump(), token=token)


@router.delete("/tokens/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_token(token_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> None:
    row = await session.get(PersonalToken, token_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(404, "Token not found")
    row.revoked_at = datetime.now(UTC)
    await session.commit()


# --- used by the extension --------------------------------------------------------------

ext = APIRouter(prefix="/extension", dependencies=[Depends(limit("ext", per_user=(600, 3600)))])


@ext.get("/ping")
async def ping(user: TokenUser) -> dict[str, str]:
    return {"email": user.email}


def _job_ids_in_url(url: str) -> tuple[str, str]:
    """(source, external id) when the URL itself identifies an ATS job, e.g. a Greenhouse
    form embedded on a company site (?gh_jid=123) or job-boards.greenhouse.io/x/jobs/123."""
    parts = urlsplit(url)
    if jid := parse_qs(parts.query).get("gh_jid"):
        return "greenhouse", jid[0]
    m = re.search(r"greenhouse\.io/[^/]+/jobs/(\d+)", url)
    if m:
        return "greenhouse", m.group(1)
    m = re.search(r"(jobs\.lever\.co|jobs\.ashbyhq\.com)/[^/]+/([0-9a-f-]{36})", url)
    if m:
        return ("lever" if "lever" in m.group(1) else "ashby"), m.group(2)
    return "", ""


def _host(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    return host.removeprefix("www.")


def _blocked_site(url: str) -> str | None:
    host = _host(url)
    return next((name for d, name in NO_FILL.items() if host == d or host.endswith("." + d)), None)


def _internshala_slug(url: str) -> str:
    """The listing's own slug: internshala.com/internship/detail/<slug> or /job/detail/<slug>."""
    m = re.search(r"/(?:internship|job)/detail/([^/?#]+)", url)
    return m.group(1).lower() if m else ""


async def _open_applications(
    session: SessionDep, user_id: uuid.UUID
) -> list[tuple[Application, Job]]:
    rows = await session.execute(
        select(Application, Job).join(Job, Job.id == Application.job_id)
        .where(Application.user_id == user_id, Application.status.in_(OPEN))
        .order_by(Application.updated_at.desc())
    )  # fmt: skip
    return [(app, job) for app, job in rows.all()]


async def _find_application(
    session: SessionDep, user_id: uuid.UUID, url: str
) -> Application | None:
    rows = await _open_applications(session, user_id)
    source, external = _job_ids_in_url(url)
    page = normalize_url(url)
    for app, job in rows:
        if source and job.source == source and job.external_id == external:
            return app
        if page and page in {normalize_url(u) for u in (app.form_url, job.apply_url, job.url) if u}:
            return app
    # Internshala's apply form lives at a different address than the listing, but carries the
    # listing's slug.
    if _host(url) == "internshala.com":
        path = urlsplit(url).path.lower()
        for app, job in rows:
            slug = _internshala_slug(job.url) or _internshala_slug(job.apply_url or "")
            if job.source == "internshala" and len(slug) > 8 and slug in path:
                return app
    return None


@ext.get("/handoffs")
async def handoffs(user: TokenUser, session: SessionDep) -> list[dict[str, str]]:
    """The student's open applications to finish on another site, newest first, for the
    extension to offer when the page's address doesn't say which job it is."""
    return [
        {"application_id": str(app.id), "role": job.role, "company": job.company}
        for app, job in await _open_applications(session, user.id)
        if app.channel == "handoff" and app.status == "needs_action"
    ][:10]


@ext.get("/kit")
async def kit(
    user: TokenUser,
    session: SessionDep,
    url: str = Query(max_length=2000),
    application_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    if site := _blocked_site(url):
        raise HTTPException(
            403,
            f"{site} doesn't allow tools that fill its forms. Copy your cover letter from "
            "FindIntern and paste it yourself.",
        )
    if application_id is not None:
        app: Application | None = await _owned(session, user.id, application_id)
        if app is not None and app.status not in OPEN:
            app = None
    else:
        app = await _find_application(session, user.id, url)
    if app is None:
        raise HTTPException(
            404,
            "No prepared application for this page. In FindIntern, open the job and press Apply.",
        )
    job = await session.get(Job, app.job_id)
    assert job is not None
    if app.status == "preparing":
        raise HTTPException(409, "FindIntern is still reading this form. Try again in a minute.")
    if app.channel == "handoff" and not app.body and not app.error:
        raise HTTPException(
            409, "FindIntern is still writing your cover letter. Try again in a minute."
        )
    answers = []
    if app.channel == "handoff":
        saved = await session.scalars(
            select(SavedAnswer).where(SavedAnswer.user_id == user.id)
            .order_by(SavedAnswer.updated_at.desc()).limit(MAX_ANSWERS)
        )  # fmt: skip
        answers = [{"question": a.question, "answer": a.answer} for a in saved]
    return {
        "application_id": str(app.id),
        "channel": app.channel,
        "role": job.role,
        "company": job.company,
        "cover_letter": app.body,
        "has_resume": bool(app.attachment_path),
        "answers": answers,
        "items": [
            {k: i[k] for k in ("key", "kind", "label", "required", "options", "value", "source",
                               "status")}
            for i in app.form_plan
            if i["status"] in ("filled", "review") and i["kind"] != "file"
        ] if app.channel == "form" else [],
        "open_questions": [i["label"] for i in app.form_plan if i["status"] == "needs_answer"],
    }  # fmt: skip


async def _owned(session: SessionDep, user_id: uuid.UUID, app_id: uuid.UUID) -> Application:
    app = await session.get(Application, app_id)
    if app is None or app.user_id != user_id:
        raise HTTPException(404, "Application not found")
    return app


@ext.get("/applications/{app_id}/resume")
async def resume(app_id: uuid.UUID, user: TokenUser, session: SessionDep) -> FileResponse:
    app = await _owned(session, user.id, app_id)
    path = resolve(user.id, app.attachment_path) if app.attachment_path else None
    if path is None or not path.exists():
        raise HTTPException(404, "No tailored resume for this application.")
    return FileResponse(path, media_type="application/pdf", filename="Resume.pdf")


@ext.post("/applications/{app_id}/submitted")
async def submitted(app_id: uuid.UUID, user: TokenUser, session: SessionDep) -> Message:
    app = await _owned(session, user.id, app_id)
    if app.status == "submitted":
        return Message(message="Already marked as applied.")
    try:
        transition(
            session, app, "submitted", actor="student", note="Submitted on the site (extension)."
        )
    except InvalidTransition as exc:
        raise HTTPException(409, str(exc)) from None
    await session.commit()
    return Message(message="Marked as applied. Good luck!")


router.include_router(ext)
