"""Emails to the student about their applications (system mailer)."""

import uuid
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Application, Job, Match, Profile, User
from app.security import create_signed_token
from app.services.mail import OutgoingEmail, render, send_email
from app.services.mail.sender import Attachment
from app.storage import resolve

ACTION_TOKEN_TTL = timedelta(days=21)


def action_link(app: Application, action: str) -> str:
    token = create_signed_token(
        "app_action", {"a": str(app.id), "u": str(app.user_id), "do": action}, ACTION_TOKEN_TTL
    )
    # Opens a confirmation page: email security scanners follow links, so a GET must not act.
    return f"{get_settings().app_url}/action?token={token}"


def _name(profile: Profile | None) -> str:
    return profile.full_name.split()[0] if profile and profile.full_name else "there"


async def send_handoff(session: AsyncSession, user: User, app: Application, job: Job) -> bool:
    profile = await session.get(Profile, user.id)
    match = await session.get(Match, app.match_id) if app.match_id else None
    text, html = render(
        "handoff",
        name=_name(profile),
        role=job.role,
        company=job.company,
        reason=app.action_reason,
        apply_url=job.apply_url or job.url,
        cover_letter=app.body,
        match_summary=(match.reasons.get("summary") if match else "") or "",
        applied_link=action_link(app, "applied"),
        skip_link=action_link(app, "skip"),
    )
    attachments = []
    if app.attachment_path:
        path = resolve(user.id, app.attachment_path)
        if path.exists():
            filename = "_".join((profile.full_name if profile else "Resume").split()) or "Resume"
            attachments.append(Attachment(f"{filename}_Resume.pdf", path.read_bytes()))
    return await send_email(
        session,
        OutgoingEmail(
            to=user.email,
            subject=f"Ready to apply: {job.role} at {job.company}"[:300],
            text=text,
            html=html,
            attachments=attachments,
        ),
        kind="handoff",
        user_id=user.id,
    )


async def send_attention(
    session: AsyncSession, user_id: uuid.UUID, subject: str, message: str, path: str, label: str
) -> None:
    user = await session.get(User, user_id)
    if user is None:
        return
    profile = await session.get(Profile, user_id)
    text, html = render(
        "attention", name=_name(profile), message=message,
        link=f"{get_settings().app_url}{path}", link_label=label,
    )  # fmt: skip
    await send_email(
        session, OutgoingEmail(to=user.email, subject=subject, text=text, html=html),
        kind="attention", user_id=user_id,
    )  # fmt: skip
