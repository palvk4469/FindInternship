"""One reminder for students who signed up but never uploaded a resume. Without one,
FindIntern has nothing to match them on, and nothing else tells them so."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import EmailLog, Profile, Resume, User, UserSettings
from app.services.mail import OutgoingEmail, render, send_email

KIND = "setup_reminder"
REMIND_AFTER = timedelta(hours=24)
# Someone who hasn't come back in three days isn't chased further.
GIVE_UP_AFTER = timedelta(hours=72)


async def send_setup_reminders(session: AsyncSession, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    has_resume = exists(select(Resume.id).where(Resume.user_id == User.id))
    # Skipped for the day's email allowance: try again next hour.
    reminded = exists(
        select(EmailLog.id).where(
            EmailLog.user_id == User.id, EmailLog.kind == KIND, EmailLog.status != "skipped"
        )
    )
    users = list(
        await session.scalars(
            select(User)
            .join(UserSettings, UserSettings.user_id == User.id)
            .where(
                User.is_active,
                ~User.is_admin,
                User.verified_at.between(now - GIVE_UP_AFTER, now - REMIND_AFTER),
                UserSettings.digest_enabled,  # the switch for FindIntern's own emails
                ~has_resume,
                ~reminded,
            )
        )
    )
    sent = 0
    for user in users:
        profile = await session.get(Profile, user.id)
        name = (profile.full_name.split()[0] if profile and profile.full_name else "") or "there"
        text, html = render(
            "setup_reminder", name=name, link=f"{get_settings().app_url}/onboarding"
        )
        email = OutgoingEmail(
            to=user.email, subject="One step left: upload your resume", text=text, html=html
        )
        if await send_email(session, email, kind=KIND, user_id=user.id):
            sent += 1
    await session.commit()
    return sent
