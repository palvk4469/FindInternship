from typing import Any

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.deps import CurrentUser, SessionDep, clear_session_cookie
from app.models import EmailLog, Preferences, Profile, Resume
from app.schemas.auth import PasswordConfirm
from app.security import verify_password
from app.storage import delete_user_files

router = APIRouter(prefix="/account", tags=["account"])


@router.get("/export")
async def export_data(user: CurrentUser, session: SessionDep) -> dict[str, Any]:
    """Everything FindIntern stores about the user, minus secrets."""
    profile = await session.get(Profile, user.id)
    prefs = await session.get(Preferences, user.id)
    resumes = await session.scalars(select(Resume).where(Resume.user_id == user.id))
    emails = await session.scalars(
        select(EmailLog).where(EmailLog.user_id == user.id).order_by(EmailLog.created_at)
    )
    return {
        "account": {"email": user.email, "created_at": user.created_at.isoformat()},
        "profile": {
            "full_name": profile.full_name,
            "phone": profile.phone,
            "location": profile.location,
            "links": profile.links,
            "work_authorization": profile.work_authorization,
            "availability": profile.availability,
            "expected_stipend": profile.expected_stipend,
            "facts": profile.facts,
        }
        if profile
        else None,
        "preferences": prefs.data if prefs else None,
        "resumes": [
            {"label": r.label, "filename": r.filename, "tags": r.tags, "text": r.text}
            for r in resumes
        ],
        "emails": [
            {
                "kind": e.kind,
                "to": e.to_address,
                "subject": e.subject,
                "status": e.status,
                "at": e.created_at.isoformat(),
            }
            for e in emails
        ],
    }


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    body: PasswordConfirm, user: CurrentUser, session: SessionDep, response: Response
) -> None:
    if not verify_password(user.password_hash, body.password):
        raise HTTPException(400, "Incorrect password.")
    await session.delete(user)  # rows cascade via ON DELETE CASCADE
    await session.commit()
    delete_user_files(user.id)
    clear_session_cookie(response)
