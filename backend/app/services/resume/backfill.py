"""Fill profiles left empty by an earlier bug: a resume was read, but the phone closed before
the profile asked for it, so the student had no skills, no preferences and no matches. Reading
a resume now fills an empty profile at once (`api/resumes.save_extraction`); this does the same
for those read before."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Profile, Resume, User
from app.schemas.profile import ExtractionResult, ProfileFacts


def _empty(profile: Profile | None) -> bool:
    facts = ProfileFacts.model_validate(profile.facts or {}) if profile else ProfileFacts()
    return not (facts.skills or facts.experience or facts.education)


async def fill_empty_profiles(session: AsyncSession, *, dry_run: bool = False) -> list[uuid.UUID]:
    """The students whose profile was (or would be) filled from their latest read resume.
    Commits unless `dry_run`; the caller queues their matching."""
    from app.api.resumes import apply_extraction

    rows = (
        await session.execute(
            select(User.id, Resume)
            .join(Resume, Resume.user_id == User.id)
            .where(User.is_active, Resume.status == "extracted")
            .order_by(User.id, Resume.created_at.desc())
        )
    ).all()
    latest: dict[uuid.UUID, Resume] = {}
    for user_id, resume in rows:
        latest.setdefault(user_id, resume)
    filled = []
    for user_id, resume in latest.items():
        if not _empty(await session.get(Profile, user_id)):
            continue
        filled.append(user_id)
        if not dry_run:
            extraction = ExtractionResult.model_validate(
                {k: v for k, v in resume.extracted.items() if k != "method"}
            )
            await apply_extraction(session, user_id, extraction)
    if not dry_run:
        await session.commit()
    return filled
