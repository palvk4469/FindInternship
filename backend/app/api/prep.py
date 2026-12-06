"""Interview prep packs built from confirmed profile facts, the job listing, and company news."""

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.deps import SessionDep, VerifiedUser
from app.models import Application, CodingProfile, Job, Outreach, Profile
from app.schemas.profile import ProfileFacts
from app.services import prep as service
from app.services.coding import insights

router = APIRouter(prefix="/prep", tags=["prep"])


@router.get("")
async def get_prep_pack(
    user: VerifiedUser,
    session: SessionDep,
    outreach: uuid.UUID | None = None,
    application: uuid.UUID | None = None,
    job: uuid.UUID | None = None,
) -> dict[str, Any]:
    job_row: Job | None = None
    if outreach is not None:
        row = await session.get(Outreach, outreach)
        if row is None or row.user_id != user.id:
            raise HTTPException(404, "Outreach not found")
        company, company_norm = row.company, row.company_norm
        if row.job_id:
            job_row = await session.get(Job, row.job_id)
    elif application is not None:
        app_row = await session.get(Application, application)
        if app_row is None or app_row.user_id != user.id:
            raise HTTPException(404, "Application not found")
        job_row = await session.get(Job, app_row.job_id)
        if job_row is None:
            raise HTTPException(404, "Job not found")
        company, company_norm = job_row.company, job_row.company_norm
    elif job is not None:
        job_row = await session.get(Job, job)
        if job_row is None:
            raise HTTPException(404, "Job not found")
        company, company_norm = job_row.company, job_row.company_norm
    else:
        raise HTTPException(400, "Provide outreach, application, or job.")

    profile = await session.get(Profile, user.id)
    facts = ProfileFacts.model_validate(profile.facts if profile and profile.facts else {})
    pack = await service.build(session, facts, company, company_norm, job_row, datetime.now(UTC))
    out = pack.to_dict()
    # Coding rounds: the student's least-practised core topics, if they linked a coding profile.
    profiles = [p for p in await session.scalars(
        select(CodingProfile).where(CodingProfile.user_id == user.id,
                                    CodingProfile.platform != "atcoder",
                                    CodingProfile.synced_at.is_not(None))
    )]  # fmt: skip
    out["coding_topics"] = [t for t in insights.topics(profiles) if t["weak"]] if profiles else []
    return out
