"""Outreach drafts: create, edit, regenerate, send, close. Nothing is sent without the student."""

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select

from app.api.settings import get_user_settings
from app.deps import SessionDep, VerifiedUser
from app.models import CompanySignal, Job, Outreach
from app.ratelimit import limit
from app.schemas.jobs import SignalBrief
from app.services import outreach as service
from app.services.applying.service import ApplyError

router = APIRouter(prefix="/outreach", tags=["outreach"])


class OutreachIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: str = Field(default="", max_length=200)
    job_id: uuid.UUID | None = None
    signal_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    to_address: EmailStr | None = None
    to_name: str = Field(default="", max_length=200)


class OutreachUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: str | None = Field(default=None, max_length=300)
    body: str | None = Field(default=None, max_length=8000)
    to_address: EmailStr | None = None
    to_name: str | None = Field(default=None, max_length=200)
    attach_resume: bool | None = None
    auto_followup: bool | None = None


class FollowupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str | None = Field(default=None, max_length=4000)


class SendIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    override_quality: bool = False


class VoiceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sample: str = Field(default="", max_length=3000)


class OutreachOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company: str
    company_norm: str
    job_id: uuid.UUID | None
    job_role: str = ""
    signal: SignalBrief | None = None
    to_address: str
    to_name: str
    subject: str
    body: str
    evidence: list[dict[str, Any]]
    quality: int
    quality_notes: list[str]
    method: str
    has_attachment: bool = False
    status: str
    error: str
    scheduled_at: datetime | None
    sent_at: datetime | None
    replied_at: datetime | None
    reply_kind: str
    followups_sent: int
    next_followup_at: datetime | None
    followup_status: str
    followup_body: str
    auto_followup: bool
    created_at: datetime


async def _out(session: SessionDep, o: Outreach) -> OutreachOut:
    out = OutreachOut.model_validate(o)
    out.has_attachment = bool(o.attachment_path)
    if o.job_id and (job := await session.get(Job, o.job_id)):
        out.job_role = job.role
    if o.signal_id and (sig := await session.get(CompanySignal, o.signal_id)):
        out.signal = SignalBrief.model_validate(sig)
    return out


async def _owned(session: SessionDep, user_id: uuid.UUID, outreach_id: uuid.UUID) -> Outreach:
    o = await session.get(Outreach, outreach_id)
    if o is None or o.user_id != user_id:
        raise HTTPException(404, "Not found")
    return o


def _apply_error(exc: ApplyError) -> HTTPException:
    if exc.code.startswith("exists:"):
        return HTTPException(409, {"message": str(exc), "id": exc.code.split(":", 1)[1]})
    return HTTPException(400, str(exc))


@router.get("")
async def list_outreach(user: VerifiedUser, session: SessionDep) -> list[OutreachOut]:
    rows = await session.scalars(
        select(Outreach).where(Outreach.user_id == user.id).order_by(Outreach.created_at.desc())
    )
    return [await _out(session, o) for o in rows]


@router.post("", status_code=201,
             dependencies=[Depends(limit("outreach_new", per_user=(40, 86_400)))])  # fmt: skip
async def create_outreach(body: OutreachIn, user: VerifiedUser, session: SessionDep) -> OutreachOut:
    try:
        o = await service.create(
            session, user, company=body.company, job_id=body.job_id, signal_id=body.signal_id,
            contact_id=body.contact_id, to_address=str(body.to_address or ""), to_name=body.to_name,
        )  # fmt: skip
    except ApplyError as exc:
        raise _apply_error(exc) from exc
    return await _out(session, o)


@router.get("/voice")
async def get_voice(user: VerifiedUser, session: SessionDep) -> VoiceIn:
    return VoiceIn(sample=(await get_user_settings(session, user.id)).voice_sample)


@router.put("/voice")
async def set_voice(body: VoiceIn, user: VerifiedUser, session: SessionDep) -> VoiceIn:
    row = await get_user_settings(session, user.id)
    row.voice_sample = body.sample.strip()
    await session.commit()
    return VoiceIn(sample=row.voice_sample)


@router.get("/{outreach_id}")
async def get_outreach(
    outreach_id: uuid.UUID, user: VerifiedUser, session: SessionDep
) -> OutreachOut:
    return await _out(session, await _owned(session, user.id, outreach_id))


@router.patch("/{outreach_id}")
async def update_outreach(
    outreach_id: uuid.UUID, body: OutreachUpdate, user: VerifiedUser, session: SessionDep
) -> OutreachOut:
    o = await _owned(session, user.id, outreach_id)
    if body.auto_followup is not None:
        o.auto_followup = body.auto_followup
    if body.model_dump(exclude_unset=True).keys() <= {"auto_followup"}:
        await session.commit()
        return await _out(session, o)
    if o.status != "draft":
        raise HTTPException(409, "Only drafts can be edited.")
    if body.subject is not None:
        o.subject = " ".join(body.subject.split())
    if body.body is not None:
        o.body = body.body.strip()
    if body.to_address is not None:
        o.to_address = str(body.to_address).lower()
    if body.to_name is not None:
        o.to_name = body.to_name.strip()
    if body.attach_resume is False:
        o.attachment_path = ""
    elif body.attach_resume and not o.attachment_path:
        job = await session.get(Job, o.job_id) if o.job_id else None
        o.attachment_path = await service._attachment(session, user, job)
    service.score(o)
    o.error = ""
    await session.commit()
    return await _out(session, o)


@router.post("/{outreach_id}/regenerate",
             dependencies=[Depends(limit("outreach_regen", per_user=(30, 86_400)))])  # fmt: skip
async def regenerate(
    outreach_id: uuid.UUID, user: VerifiedUser, session: SessionDep
) -> OutreachOut:
    o = await _owned(session, user.id, outreach_id)
    if o.status != "draft":
        raise HTTPException(409, "Only drafts can be rewritten.")
    try:
        await service.write_draft(session, user, o)
    except ApplyError as exc:
        raise _apply_error(exc) from exc
    await session.commit()
    return await _out(session, o)


@router.post("/{outreach_id}/send")
async def send(
    outreach_id: uuid.UUID, body: SendIn, user: VerifiedUser, session: SessionDep
) -> OutreachOut:
    o = await _owned(session, user.id, outreach_id)
    if o.status != "draft":
        raise HTTPException(409, "This email isn't a draft any more.")
    now = datetime.now(UTC)
    result = await service.send_check(session, o, now, override_quality=body.override_quality)
    if not result.ok:
        raise HTTPException(400, {"code": result.code, "message": result.message})
    await service.queue(session, o, now)
    await session.commit()
    return await _out(session, o)


@router.post("/{outreach_id}/followup")
async def send_followup(
    outreach_id: uuid.UUID, body: FollowupIn, user: VerifiedUser, session: SessionDep
) -> OutreachOut:
    """Approve the prepared follow-up (optionally edited). It's sent in the same thread."""
    o = await _owned(session, user.id, outreach_id)
    if o.status != "sent" or o.followup_status != "ready":
        raise HTTPException(409, "There's no follow-up waiting for this email.")
    if body.body is not None and body.body.strip():
        o.followup_body = body.body.strip()
    o.followup_status, o.followup_scheduled_at, o.error = "queued", datetime.now(UTC), ""
    await session.commit()
    return await _out(session, o)


@router.delete("/{outreach_id}/followup")
async def skip_followups(
    outreach_id: uuid.UUID, user: VerifiedUser, session: SessionDep
) -> OutreachOut:
    """No more follow-ups for this email."""
    o = await _owned(session, user.id, outreach_id)
    if o.followup_status in ("queued", "sending"):
        raise HTTPException(409, "This follow-up is already on its way.")
    o.followup_status, o.followup_body, o.next_followup_at = "", "", None
    await session.commit()
    return await _out(session, o)


@router.post("/{outreach_id}/replied")
async def mark_replied(
    outreach_id: uuid.UUID, user: VerifiedUser, session: SessionDep
) -> OutreachOut:
    """They answered (seen in the student's inbox without reply tracking): stop follow-ups."""
    o = await _owned(session, user.id, outreach_id)
    if o.status != "sent":
        raise HTTPException(409, "Only sent emails can be marked as replied.")
    o.status, o.replied_at, o.reply_kind = "replied", datetime.now(UTC), "neutral"
    o.followup_status, o.followup_body, o.next_followup_at = "", "", None
    await session.commit()
    return await _out(session, o)


@router.post("/{outreach_id}/cancel")
async def cancel(outreach_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> OutreachOut:
    """Back to draft before it goes out."""
    o = await _owned(session, user.id, outreach_id)
    if o.status != "queued":
        raise HTTPException(409, "Only a queued email can be stopped.")
    o.status, o.scheduled_at = "draft", None
    await session.commit()
    return await _out(session, o)


@router.post("/{outreach_id}/close")
async def close(outreach_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> OutreachOut:
    o = await _owned(session, user.id, outreach_id)
    if o.status in ("queued", "sending"):
        raise HTTPException(409, "Stop it from sending first.")
    o.status, o.next_followup_at = "closed", None
    await session.commit()
    return await _out(session, o)


@router.delete("/{outreach_id}", status_code=204)
async def delete_draft(outreach_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> Response:
    o = await _owned(session, user.id, outreach_id)
    if o.status != "draft":
        raise HTTPException(409, "Only drafts can be deleted. Close it instead.")
    await session.delete(o)
    await session.commit()
    return Response(status_code=204)
