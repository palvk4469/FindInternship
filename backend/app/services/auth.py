"""One-time codes for email verification and password reset."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EmailOTP, User
from app.security import generate_otp, hash_otp, otp_matches
from app.services.mail import OutgoingEmail, render, send_email

log = logging.getLogger(__name__)

Purpose = Literal["verify", "reset"]
OTP_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_CODES_PER_HOUR = 5

_COPY = {
    "verify": ("Your FindIntern verification code", "Use this code to verify your email address:"),
    "reset": ("Your FindIntern password reset code", "Use this code to reset your password:"),
}


def now() -> datetime:
    return datetime.now(UTC)


async def issue_otp(session: AsyncSession, user: User, purpose: Purpose) -> bool:
    """Create and email a new code. Returns False if throttled (caller stays silent about it,
    so responses don't reveal whether an account exists)."""
    t = now()
    recent = await session.scalars(
        select(EmailOTP.created_at)
        .where(EmailOTP.user_id == user.id, EmailOTP.purpose == purpose)
        .where(EmailOTP.created_at > t - timedelta(hours=1))
        .order_by(EmailOTP.created_at.desc())
    )
    times = list(recent)
    if times and times[0] > t - RESEND_COOLDOWN:
        return False
    if len(times) >= MAX_CODES_PER_HOUR:
        return False

    # Only the newest code is ever valid.
    await session.execute(
        update(EmailOTP)
        .where(EmailOTP.user_id == user.id, EmailOTP.purpose == purpose)
        .where(EmailOTP.consumed_at.is_(None))
        .values(consumed_at=t)
    )
    code = generate_otp()
    session.add(
        EmailOTP(
            user_id=user.id,
            purpose=purpose,
            code_hash=hash_otp(code),
            expires_at=t + OTP_TTL,
            created_at=t,
        )
    )
    # Save the code before sending: the send can take seconds, and an open transaction would hold
    # one of the API's few database connections all that time. A failed send needs a new code.
    await session.commit()
    subject, intro = _COPY[purpose]
    text, html = render("otp", code=code, intro=intro, minutes=int(OTP_TTL.total_seconds() // 60))
    await send_email(
        session,
        OutgoingEmail(to=user.email, subject=subject, text=text, html=html),
        kind=f"otp_{purpose}",
        user_id=user.id,
    )
    return True


class OTPError(Exception):
    """Message is shown to the user."""


async def consume_otp(session: AsyncSession, user: User, purpose: Purpose, code: str) -> None:
    """Raise OTPError unless `code` is the user's current, unexpired code."""
    otp = await session.scalar(
        select(EmailOTP)
        .where(EmailOTP.user_id == user.id, EmailOTP.purpose == purpose)
        .where(EmailOTP.consumed_at.is_(None))
        .order_by(EmailOTP.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    if otp is None or otp.expires_at <= now():
        raise OTPError("This code has expired. Request a new one.")
    if otp.attempts >= MAX_ATTEMPTS:
        raise OTPError("Too many incorrect attempts. Request a new code.")
    otp.attempts += 1
    if not otp_matches(code, otp.code_hash):
        left = MAX_ATTEMPTS - otp.attempts
        raise OTPError(
            f"Incorrect code. {left} attempt{'s' if left != 1 else ''} left."
            if left
            else "Too many incorrect attempts. Request a new code."
        )
    otp.consumed_at = now()
