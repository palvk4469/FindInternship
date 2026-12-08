from typing import Any

from fastapi import APIRouter

from app.deps import SessionDep, VerifiedUser
from app.models import Preferences, Profile
from app.schemas.preferences import PreferencesData
from app.schemas.profile import FactsUpdate, Links, ProfileFacts, ProfileIn, ProfileOut
from app.services.auth import now
from app.services.career import years_of_experience
from app.services.resume.merge import ensure_ids
from app.workers.queue import enqueue

router = APIRouter(tags=["profile"])


async def get_profile(session: SessionDep, user_id: Any) -> Profile:
    profile = await session.get(Profile, user_id)
    if profile is None:
        profile = Profile(user_id=user_id)
        session.add(profile)
        await session.flush()
    return profile


def profile_out(profile: Profile) -> ProfileOut:
    return ProfileOut(
        full_name=profile.full_name,
        phone=profile.phone,
        location=profile.location,
        links=Links.model_validate(profile.links or {}),
        work_authorization=profile.work_authorization,
        availability=profile.availability,
        expected_stipend=profile.expected_stipend,
        current_ctc=profile.current_ctc,
        expected_ctc=profile.expected_ctc,
        notice_period_days=profile.notice_period_days,
        facts=ProfileFacts.model_validate(profile.facts or {}),
        facts_confirmed_at=profile.facts_confirmed_at,
    )


@router.get("/profile")
async def read_profile(user: VerifiedUser, session: SessionDep) -> ProfileOut:
    profile = await get_profile(session, user.id)
    await session.commit()
    return profile_out(profile)


@router.put("/profile")
async def update_profile(body: ProfileIn, user: VerifiedUser, session: SessionDep) -> ProfileOut:
    profile = await get_profile(session, user.id)
    data = body.model_dump()
    data["links"] = body.links.model_dump()
    for key, value in data.items():
        setattr(profile, key, value)
    await session.commit()
    return profile_out(profile)


@router.put("/profile/facts")
async def update_facts(body: FactsUpdate, user: VerifiedUser, session: SessionDep) -> ProfileOut:
    profile = await get_profile(session, user.id)
    profile.facts = ensure_ids(body.facts).model_dump()
    # Any edit needs a fresh confirmation before tailoring may use the facts.
    profile.facts_confirmed_at = now() if body.confirm else None
    await session.commit()
    if body.confirm:
        await enqueue("match_user", str(user.id))
    return profile_out(profile)


@router.get("/preferences")
async def read_preferences(user: VerifiedUser, session: SessionDep) -> PreferencesData:
    prefs = await session.get(Preferences, user.id)
    data = PreferencesData.model_validate(prefs.data if prefs else {})
    if data.experience_years is None:
        # Never set: show what the resume says, so there's nothing to fill in.
        profile = await session.get(Profile, user.id)
        if profile and profile.facts:
            data.experience_years = years_of_experience(ProfileFacts.model_validate(profile.facts))
    return data


@router.put("/preferences")
async def update_preferences(
    body: PreferencesData, user: VerifiedUser, session: SessionDep
) -> PreferencesData:
    prefs = await session.get(Preferences, user.id)
    if prefs is None:
        prefs = Preferences(user_id=user.id)
        session.add(prefs)
    prefs.data = body.model_dump(mode="json")
    await session.commit()
    await enqueue("match_user", str(user.id))
    return body
