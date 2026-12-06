from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from app.deps import CurrentUser, SessionDep, clear_session_cookie
from app.models import (
    Application,
    CodingProfile,
    CompanyContact,
    EmailLog,
    Job,
    Match,
    Outreach,
    PersonalToken,
    PlatformReview,
    Preferences,
    Profile,
    ProgramReminder,
    ReferralLead,
    Resume,
    SavedAnswer,
    SupportAction,
    Watch,
)
from app.ratelimit import limit
from app.schemas.auth import PasswordConfirm
from app.security import verify_password
from app.storage import delete_user_files

router = APIRouter(prefix="/account", tags=["account"])


@router.get("/export")
async def export_data(user: CurrentUser, session: SessionDep) -> dict[str, Any]:
    """Everything FindIntern stores about the user (files are downloaded separately), minus
    secrets."""
    profile = await session.get(Profile, user.id)
    prefs = await session.get(Preferences, user.id)
    resumes = await session.scalars(select(Resume).where(Resume.user_id == user.id))
    emails = await session.scalars(
        select(EmailLog).where(EmailLog.user_id == user.id).order_by(EmailLog.created_at)
    )
    applications = await session.execute(
        select(Application, Job).join(Job, Job.id == Application.job_id)
        .where(Application.user_id == user.id).order_by(Application.created_at)
    )  # fmt: skip
    matches = await session.execute(
        select(Match, Job).join(Job, Job.id == Match.job_id).where(Match.user_id == user.id)
    )
    answers = await session.scalars(select(SavedAnswer).where(SavedAnswer.user_id == user.id))
    tokens = await session.scalars(select(PersonalToken).where(PersonalToken.user_id == user.id))
    watches = await session.scalars(select(Watch).where(Watch.user_id == user.id))
    reminders = await session.scalars(
        select(ProgramReminder.program_id).where(ProgramReminder.user_id == user.id)
    )
    outreach = await session.scalars(
        select(Outreach).where(Outreach.user_id == user.id).order_by(Outreach.created_at)
    )
    saved_contacts = await session.scalars(
        select(CompanyContact).where(CompanyContact.owner_id == user.id)
    )
    referrals = await session.scalars(
        select(ReferralLead).where(ReferralLead.user_id == user.id)
        .order_by(ReferralLead.created_at)
    )  # fmt: skip
    coding = await session.scalars(select(CodingProfile).where(CodingProfile.user_id == user.id))
    reviews = await session.scalars(select(PlatformReview).where(PlatformReview.user_id == user.id))
    support = await session.scalars(
        select(SupportAction).where(SupportAction.user_id == user.id)
        .order_by(SupportAction.created_at)
    )  # fmt: skip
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
        "applications": [
            {
                "role": j.role,
                "company": j.company,
                "url": j.url,
                "channel": a.channel,
                "status": a.status,
                "to": a.to_address,
                "subject": a.subject,
                "body": a.body,
                "created_at": a.created_at.isoformat(),
                "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            }
            for a, j in applications
        ],
        "matches": [
            {"role": j.role, "company": j.company, "score": m.score, "decision": m.decision}
            for m, j in matches
        ],
        "saved_answers": [{"question": a.question, "answer": a.answer} for a in answers],
        "following": [
            {
                "company": w.company,
                "query": w.query,
                "filters": w.filters,
                "created_at": w.created_at.isoformat(),
            }
            for w in watches
        ],  # fmt: skip
        "program_reminders": list(reminders),
        "outreach": [
            {
                "company": o.company,
                "to": o.to_address,
                "subject": o.subject,
                "body": o.body,
                "status": o.status,
                "sent_at": o.sent_at.isoformat() if o.sent_at else None,
                "replied_at": o.replied_at.isoformat() if o.replied_at else None,
                "reply_kind": o.reply_kind,
                "created_at": o.created_at.isoformat(),
            }
            for o in outreach
        ],
        "saved_contacts": [
            {"company": c.company, "email": c.email, "name": c.name, "title": c.title}
            for c in saved_contacts
        ],
        "referrals": [
            {
                "company": r.company,
                "role": r.role,
                "poster_name": r.poster_name,
                "post_url": r.post_url,
                "post_text": r.post_text,
                "note": r.note,
                "message": r.message,
                "status": r.status,
                "notes": r.notes,
                "created_at": r.created_at.isoformat(),
            }
            for r in referrals
        ],
        "coding_profiles": [
            {
                "platform": c.platform,
                "handle": c.handle,
                "verified": c.verified_at is not None,
                "rating": c.rating,
                "max_rating": c.max_rating,
                "solved_total": c.solved_total,
                "synced_at": c.synced_at.isoformat() if c.synced_at else None,
            }
            for c in coding
        ],
        "reviews": [
            {
                "rating": r.rating,
                "title": r.title,
                "comment": r.comment,
                "feature_area": r.feature_area,
                "outcome_tag": r.outcome_tag,
                "created_at": r.created_at.isoformat(),
            }
            for r in reviews
        ],
        "support": [
            {
                "kind": a.kind,
                "supporter_name": a.supporter_name,
                "channel": a.channel,
                "purpose": a.purpose,
                "amount_inr": a.amount_inr,
                "milestone": a.milestone,
                "note": a.note,
                "public": a.is_public,
                "created_at": a.created_at.isoformat(),
            }
            for a in support
        ],
        "access_tokens": [
            {
                "name": t.name,
                "prefix": t.prefix,
                "created_at": t.created_at.isoformat(),
                "revoked": t.revoked_at is not None,
            }
            for t in tokens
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


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(limit("account_delete", per_user=(10, 3600)))],
)
async def delete_account(
    body: PasswordConfirm, user: CurrentUser, session: SessionDep, response: Response
) -> None:
    if user.password_hash.startswith("!"):
        raise HTTPException(
            400,
            "You sign in with Google, so there's no password yet. Use “Forgot your password?” "
            "to set one, then delete your account.",
        )
    if not await verify_password(user.password_hash, body.password):
        raise HTTPException(400, "Incorrect password.")
    await session.delete(user)  # rows cascade via ON DELETE CASCADE
    await session.commit()
    delete_user_files(user.id)
    clear_session_cookie(response)
