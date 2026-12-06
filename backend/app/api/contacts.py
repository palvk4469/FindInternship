"""Hiring contacts companies published, contacts students add for themselves, and opt-out."""

import uuid
from datetime import datetime, timedelta
from urllib.parse import quote_plus

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.config import get_settings
from app.deps import SessionDep, VerifiedUser
from app.models import CompanyContact
from app.ratelimit import limit
from app.schemas.auth import Message
from app.security import create_signed_token, decode_signed_token
from app.services import contacts
from app.services.mail import OutgoingEmail, render, send_email

router = APIRouter(tags=["contacts"])

OPTOUT_TTL = timedelta(hours=24)


class ContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company: str
    email: str
    name: str
    title: str
    kind: str
    source: str
    source_url: str
    free_mail: bool
    found_at: datetime
    mine: bool = False


class CompanyContacts(BaseModel):
    company_norm: str
    contacts: list[ContactOut]
    # People search for the student to open themselves: FindIntern never reads LinkedIn.
    linkedin_search: str


class ContactIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: str = Field(min_length=1, max_length=200)
    email: EmailStr
    name: str = Field(default="", max_length=200)
    title: str = Field(default="", max_length=200)


class OptOutIn(BaseModel):
    email: EmailStr


class OptOutConfirm(BaseModel):
    token: str = Field(min_length=10, max_length=2000)


def _out(row: CompanyContact, user_id: uuid.UUID) -> ContactOut:
    out = ContactOut.model_validate(row)
    out.mine = row.owner_id == user_id
    return out


@router.get("/companies/{company_norm}/contacts")
async def company_contacts(
    company_norm: str, user: VerifiedUser, session: SessionDep, company: str = ""
) -> CompanyContacts:
    rows = await contacts.visible(session, company_norm[:200], user.id)
    name = company or (rows[0].company if rows else company_norm)
    search = quote_plus(f"{name} founder OR recruiter OR talent")
    return CompanyContacts(
        company_norm=company_norm,
        contacts=[_out(r, user.id) for r in rows],
        linkedin_search=f"https://www.linkedin.com/search/results/people/?keywords={search}",
    )


@router.post(
    "/contacts", status_code=201, dependencies=[Depends(limit("contacts", per_user=(30, 86_400)))]
)
async def add_contact(body: ContactIn, user: VerifiedUser, session: SessionDep) -> ContactOut:
    row = await contacts.add_own(
        session, user.id, body.company.strip(), body.email, body.name.strip(), body.title.strip()
    )
    if row is None:
        raise HTTPException(422, "The owner of this address asked not to be contacted.")
    return _out(row, user.id)


@router.delete("/contacts/{contact_id}", status_code=204)
async def delete_contact(
    contact_id: uuid.UUID, user: VerifiedUser, session: SessionDep
) -> Response:
    row = await session.get(CompanyContact, contact_id)
    if row is None or row.owner_id != user.id:
        raise HTTPException(404, "Not found")
    await session.delete(row)
    await session.commit()
    return Response(status_code=204)


@router.post(
    "/public/contacts/optout",
    dependencies=[Depends(limit("optout", per_ip=(5, 3600), per_email=(2, 86_400)))],
)
async def request_opt_out(body: OptOutIn, session: SessionDep) -> Message:
    """Emails a confirmation link, so nobody can remove someone else's address."""
    email = str(body.email).lower()
    token = create_signed_token("contact_optout", {"email": email}, OPTOUT_TTL)
    link = f"{get_settings().app_url}/contacts/optout?token={token}"
    text, html = render("contact_optout", link=link)
    await send_email(
        session,
        OutgoingEmail(to=email, subject="Remove your address from FindIntern", text=text,
                      html=html),
        kind="contact_optout",
    )  # fmt: skip
    return Message(message="Check your inbox for a link to confirm.")


@router.post(
    "/public/contacts/optout/confirm",
    dependencies=[Depends(limit("optout_confirm", per_ip=(20, 3600)))],
)
async def confirm_opt_out(body: OptOutConfirm, session: SessionDep) -> Message:
    data = decode_signed_token(body.token, "contact_optout")
    if not data or not data.get("email"):
        raise HTTPException(400, "This link has expired. Ask for a new one.")
    await contacts.opt_out(session, str(data["email"]))
    return Message(message="Done. FindIntern won't show or email this address again.")
