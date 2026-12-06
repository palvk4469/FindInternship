"""Referral leads: parse a pasted post, track who might refer you, draft the ask you send."""

import uuid
from datetime import datetime
from typing import Any, Literal, get_args

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select

from app.deps import SessionDep, VerifiedUser
from app.models import Job, ReferralLead
from app.models.referral import STATUSES
from app.ratelimit import limit
from app.services import outreach as outreach_service
from app.services import referrals as service
from app.services.applying.service import ApplyError
from app.services.outreach.draft import NOTE_MAX
from app.sources.normalize import normalize_company, safe_url

router = APIRouter(prefix="/referrals", tags=["referrals"])

Status = Literal["new", "asked", "referred", "applied", "declined", "closed"]


class PasteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=10_000)


class ParsedOut(BaseModel):
    company: str
    role: str
    poster_name: str
    poster_headline: str
    post_url: str
    apply_url: str
    contact_email: str
    deadline: str
    links: list[str]


class LeadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: uuid.UUID | None = None
    post_text: str = Field(default="", max_length=10_000)
    company: str = Field(default="", max_length=200)
    role: str = Field(default="", max_length=200)
    poster_name: str = Field(default="", max_length=200)
    poster_headline: str = Field(default="", max_length=300)
    post_url: str = Field(default="", max_length=500)
    apply_url: str = Field(default="", max_length=1000)
    contact_email: EmailStr | Literal[""] = ""
    deadline: str = Field(default="", max_length=60)


class LeadUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Status | None = None
    company: str | None = Field(default=None, max_length=200)
    role: str | None = Field(default=None, max_length=200)
    poster_name: str | None = Field(default=None, max_length=200)
    poster_headline: str | None = Field(default=None, max_length=300)
    apply_url: str | None = Field(default=None, max_length=1000)
    contact_email: EmailStr | Literal[""] | None = None
    note: str | None = Field(default=None, max_length=NOTE_MAX)
    message: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=4000)
    follow_up_at: datetime | None = None
    clear_follow_up: bool = False


class LeadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company: str
    role: str
    job_id: uuid.UUID | None
    job_url: str = ""
    job_role: str = ""
    post_url: str
    post_text: str
    poster_name: str
    poster_headline: str
    contact_email: str
    apply_url: str
    deadline: str
    note: str
    message: str
    method: str
    evidence: list[dict[str, Any]]
    status: str
    follow_up_at: datetime | None
    notes: str
    people_search: list[dict[str, str]] = []
    created_at: datetime
    updated_at: datetime


async def _out(session: SessionDep, lead: ReferralLead) -> LeadOut:
    out = LeadOut.model_validate(lead)
    if lead.job_id and (job := await session.get(Job, lead.job_id)):
        out.job_url, out.job_role = job.url, job.role
    out.people_search = service.people_search(lead.company, lead.role or out.job_role)
    return out


async def _owned(session: SessionDep, user_id: uuid.UUID, lead_id: uuid.UUID) -> ReferralLead:
    lead = await session.get(ReferralLead, lead_id)
    if lead is None or lead.user_id != user_id:
        raise HTTPException(404, "Not found")
    return lead


def _link(url: str) -> str:
    url = url.strip()
    return safe_url(url.strip())[:1000] if url.strip() else ""


@router.post("/parse", dependencies=[Depends(limit("referral_parse", per_user=(200, 86_400)))])
async def parse(body: PasteIn, user: VerifiedUser, session: SessionDep) -> ParsedOut:
    known = await service.known_companies(session, body.text)
    return ParsedOut(**service.parse_post(body.text, known).as_dict())


@router.get("")
async def list_leads(
    user: VerifiedUser, session: SessionDep, status: Status | None = None
) -> list[LeadOut]:
    stmt = select(ReferralLead).where(ReferralLead.user_id == user.id)
    if status:
        stmt = stmt.where(ReferralLead.status == status)
    rows = await session.scalars(stmt.order_by(ReferralLead.updated_at.desc()).limit(500))
    return [await _out(session, lead) for lead in rows]


@router.post("", status_code=201,
             dependencies=[Depends(limit("referral_new", per_user=(50, 86_400)))])  # fmt: skip
async def create_lead(body: LeadIn, user: VerifiedUser, session: SessionDep) -> LeadOut:
    job = await session.get(Job, body.job_id) if body.job_id else None
    if body.job_id and job is None:
        raise HTTPException(404, "Job not found")
    if job is not None and not body.post_text.strip():  # one lead per job: reopen it
        existing = await session.scalar(
            select(ReferralLead).where(ReferralLead.user_id == user.id,
                                       ReferralLead.job_id == job.id)
        )  # fmt: skip
        if existing is not None:
            return await _out(session, existing)
    parsed = service.parse_post(body.post_text) if body.post_text.strip() else None
    company = body.company.strip() or (job.company if job else parsed.company if parsed else "")
    if not normalize_company(company):
        raise HTTPException(400, "Which company is this referral for?")
    lead = ReferralLead(
        user_id=user.id, company=company[:200], company_norm=normalize_company(company),
        role=(body.role.strip() or (job.role if job else parsed.role if parsed else ""))[:200],
        job_id=job.id if job else None, post_text=body.post_text.strip(),
        post_url=_link(body.post_url or (parsed.post_url if parsed else "")),
        apply_url=_link(body.apply_url or (parsed.apply_url if parsed else "")
                        or (job.apply_url if job and job.apply_url.startswith("http") else "")),
        poster_name=(body.poster_name or (parsed.poster_name if parsed else "")).strip(),
        poster_headline=(
            body.poster_headline or (parsed.poster_headline if parsed else "")
        ).strip(),
        contact_email=str(body.contact_email or (parsed.contact_email if parsed else "")).lower(),
        deadline=(body.deadline or (parsed.deadline if parsed else "")).strip(),
    )  # fmt: skip
    if lead.job_id is None and (linked := await service.link_job(session, lead)):
        lead.job_id = linked.id
    session.add(lead)
    await session.commit()
    return await _out(session, lead)


@router.get("/{lead_id}")
async def get_lead(lead_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> LeadOut:
    return await _out(session, await _owned(session, user.id, lead_id))


@router.patch("/{lead_id}")
async def update_lead(
    lead_id: uuid.UUID, body: LeadUpdate, user: VerifiedUser, session: SessionDep
) -> LeadOut:
    lead = await _owned(session, user.id, lead_id)
    changes = body.model_dump(exclude_unset=True, exclude={"clear_follow_up"})
    for key in ("status", "role", "poster_name", "poster_headline", "note", "message", "notes"):
        if changes.get(key) is not None:
            setattr(
                lead, key, changes[key].strip() if isinstance(changes[key], str) else changes[key]
            )
    if body.company is not None:
        if not normalize_company(body.company):
            raise HTTPException(400, "Which company is this referral for?")
        lead.company, lead.company_norm = body.company.strip(), normalize_company(body.company)
    if body.apply_url is not None:
        lead.apply_url = _link(body.apply_url)
    if body.contact_email is not None:
        lead.contact_email = str(body.contact_email).lower()
    if body.follow_up_at is not None:
        lead.follow_up_at = body.follow_up_at
    if body.clear_follow_up:
        lead.follow_up_at = None
    await session.commit()
    await session.refresh(lead)
    return await _out(session, lead)


@router.post("/{lead_id}/draft",
             dependencies=[Depends(limit("referral_draft", per_user=(40, 86_400)))])  # fmt: skip
async def draft(lead_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> LeadOut:
    lead = await _owned(session, user.id, lead_id)
    try:
        await service.draft_request(session, user, lead)
    except ApplyError as exc:
        raise HTTPException(400, str(exc)) from exc
    await session.commit()
    await session.refresh(lead)
    return await _out(session, lead)


class EmailOut(BaseModel):
    outreach_id: uuid.UUID


@router.post("/{lead_id}/email", status_code=201,
             dependencies=[Depends(limit("outreach_new", per_user=(40, 86_400)))])  # fmt: skip
async def to_email(lead_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> EmailOut:
    """The post gave an email: draft a cold email instead, through the normal outreach checks."""
    lead = await _owned(session, user.id, lead_id)
    if not lead.contact_email:
        raise HTTPException(400, "This post has no email address to write to.")
    try:
        o = await outreach_service.create(
            session, user, company=lead.company, job_id=lead.job_id,
            to_address=lead.contact_email, to_name=lead.poster_name,
        )  # fmt: skip
    except ApplyError as exc:
        if exc.code.startswith("exists:"):
            raise HTTPException(
                409, {"message": str(exc), "id": exc.code.split(":", 1)[1]}
            ) from exc
        raise HTTPException(400, str(exc)) from exc
    if lead.status == "new":
        lead.status = "asked"
        await session.commit()
    return EmailOut(outreach_id=o.id)


@router.delete("/{lead_id}", status_code=204)
async def delete_lead(lead_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> Response:
    await session.delete(await _owned(session, user.id, lead_id))
    await session.commit()
    return Response(status_code=204)


assert set(STATUSES) == set(get_args(Status))  # noqa: S101  (the model and API agree)
