"""Tell students when a program they asked about is about to open (see `programs.py`)."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Profile, ProgramReminder, User, UserSettings
from app.services import telegram
from app.services.mail import OutgoingEmail, render, send_email
from app.services.programs import current, next_opening


async def send_program_reminders(session: AsyncSession, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    today = now.date()
    programs = {p.id: p for p in current(today)}
    sent = 0
    rows = (
        await session.execute(
            select(ProgramReminder, User, UserSettings)
            .join(User, User.id == ProgramReminder.user_id)
            .join(UserSettings, UserSettings.user_id == User.id)
            .where(User.is_active, User.verified_at.is_not(None))
        )
    ).all()
    for reminder, user, settings in rows:
        program = programs.get(reminder.program_id)
        start = next_opening(program, today) if program else None
        if program is None or start is None or reminder.last_sent == f"{start:%Y-%m}":
            continue
        profile = await session.get(Profile, user.id)
        name = profile.full_name.split()[0] if profile and profile.full_name else "there"
        month = f"{start:%B %Y}"
        text, html = render(
            "program_reminder", name=name, program=program.name, month=month,
            applications=program.applications, url=str(program.url),
        )  # fmt: skip
        await send_email(
            session,
            OutgoingEmail(
                to=user.email, text=text, html=html,
                subject=f"{program.name}: applications usually open in {start:%B}",
            ),
            kind="program_reminder", user_id=user.id,
        )  # fmt: skip
        if settings.telegram_chat_id and telegram.enabled():
            await telegram.send_message(
                settings.telegram_chat_id,
                f"{program.name}: applications usually open in {month}.\n\n"
                f"{program.applications}\n\nOfficial page: {program.url}",
            )
        reminder.last_sent = f"{start:%Y-%m}"
        sent += 1
    await session.commit()
    return sent
