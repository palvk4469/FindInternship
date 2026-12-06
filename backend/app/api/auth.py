"""Sign-up, email verification, login and password reset.

Responses to sign-up, resend and forgot-password are identical whether or not the email is
registered, so the API can't be used to discover who has an account.
"""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select

from app.config import get_settings
from app.deps import CurrentUser, SessionDep, clear_session_cookie, set_session_cookie
from app.models import Preferences, Profile, Resume, User, UserSettings
from app.ratelimit import limit
from app.schemas.auth import (
    ChangePasswordRequest,
    Credentials,
    EmailOnly,
    Message,
    ResetRequest,
    UserOut,
    VerifyRequest,
)
from app.security import (
    DUMMY_PASSWORD_HASH,
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.services.auth import OTPError, consume_otp, issue_otp, now
from app.services.llm import get_llm
from app.services.mail import OutgoingEmail, render, send_email

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILED_LOGINS = 5
LOCKOUT = timedelta(minutes=15)
CHECK_EMAIL = "If that address can be used, we've sent it a 6-digit code."


async def _user_by_email(session: SessionDep, email: str) -> User | None:
    return await session.scalar(select(User).where(User.email == email))


def _check_password_rules(email: str, password: str) -> None:
    if password.strip().lower() == email or password.lower() == email.split("@")[0]:
        raise HTTPException(422, "Choose a password that isn't your email address.")
    if len(set(password)) < 4:
        raise HTTPException(422, "That password is too easy to guess.")


async def user_out(session: SessionDep, user: User) -> UserOut:
    profile = await session.get(Profile, user.id)
    prefs = await session.get(Preferences, user.id)
    settings = await session.get(UserSettings, user.id)
    resume_count = (
        await session.scalar(select(func.count()).where(Resume.user_id == user.id))
    ) or 0
    return UserOut(
        id=user.id,
        email=user.email,
        verified=user.verified_at is not None,
        is_admin=user.is_admin,
        created_at=user.created_at,
        onboarding={
            "profile": bool(profile and profile.full_name),
            "resumes": resume_count > 0,
            "facts_confirmed": bool(profile and profile.facts_confirmed_at),
            "preferences": bool(prefs and prefs.data.get("roles")),
            "email": bool(settings and settings.smtp_verified),
            "llm": get_llm(settings) is not None,
        },
    )


@router.post(
    "/signup",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit("signup", per_ip=(10, 3600), per_email=(3, 3600)))],
)
async def signup(body: Credentials, session: SessionDep) -> Message:
    _check_password_rules(body.email, body.password)
    config = get_settings()
    domain = body.email.rpartition("@")[2]
    if config.allowed_email_domains and domain not in config.allowed_email_domains:
        allowed = ", ".join(f"@{d}" for d in config.allowed_email_domains)
        raise HTTPException(403, f"Sign-up on this FindIntern is limited to {allowed} addresses.")
    if not config.signups_open and await session.scalar(select(func.count()).select_from(User)):
        raise HTTPException(
            403, "Sign-ups are closed on this FindIntern. Ask the admin to invite you."
        )
    if (
        config.max_users
        and (
            await session.scalar(
                select(func.count()).select_from(User).where(User.verified_at.is_not(None))
            )
            or 0
        )
        >= config.max_users
    ):
        # Checked before looking the email up, so a full server still reveals nothing about it.
        raise HTTPException(403, "This FindIntern is full for now. You can run your own copy.")
    user = await _user_by_email(session, body.email)
    if user is None:
        user = User(email=body.email, password_hash=await hash_password(body.password))
        session.add(user)
        await session.flush()
        await issue_otp(session, user, "verify")
    elif user.verified_at is None:
        # Unfinished sign-up: let the latest password win and send a fresh code.
        user.password_hash = await hash_password(body.password)
        await issue_otp(session, user, "verify")
    else:
        text, html = render("account_exists")
        await send_email(
            session,
            OutgoingEmail(
                to=user.email, subject="You already have a FindIntern account", text=text, html=html
            ),
            kind="account_exists",
            user_id=user.id,
        )
    await session.commit()
    return Message(message=CHECK_EMAIL)


@router.post("/verify", dependencies=[Depends(limit("verify", per_ip=(30, 900)))])
async def verify(body: VerifyRequest, session: SessionDep, response: Response) -> UserOut:
    user = await _user_by_email(session, body.email)
    if user is None or user.verified_at is not None:
        raise HTTPException(400, "This code has expired. Request a new one.")
    try:
        await consume_otp(session, user, "verify", body.code)
    except OTPError as exc:
        await session.commit()  # persist the attempt counter
        raise HTTPException(400, str(exc)) from None
    user.verified_at = now()
    await _maybe_make_admin(session, user)
    session.add_all([Profile(user_id=user.id), UserSettings(user_id=user.id)])
    await session.commit()
    set_session_cookie(response, user)
    return await user_out(session, user)


async def _maybe_make_admin(session: SessionDep, user: User) -> None:
    """ADMIN_EMAIL if set; otherwise the first person to verify an account on a fresh install."""
    configured = get_settings().admin_email.strip().lower()
    if configured:
        user.is_admin = user.email == configured
        return
    has_admin = await session.scalar(select(func.count()).where(User.is_admin.is_(True)))
    if not has_admin:
        user.is_admin = True


@router.post(
    "/resend",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit("resend", per_ip=(10, 3600), per_email=(5, 3600)))],
)
async def resend(body: EmailOnly, session: SessionDep) -> Message:
    user = await _user_by_email(session, body.email)
    if user is not None and user.verified_at is None:
        await issue_otp(session, user, "verify")
        await session.commit()
    return Message(message=CHECK_EMAIL)


@router.post(
    "/login", dependencies=[Depends(limit("login", per_ip=(30, 900), per_email=(15, 900)))]
)
async def login(body: Credentials, session: SessionDep, response: Response) -> UserOut:
    invalid = HTTPException(401, "Incorrect email or password.")
    user = await _user_by_email(session, body.email)
    if user is None:
        await verify_password(DUMMY_PASSWORD_HASH, body.password)  # equalize timing
        raise invalid
    if user.locked_until and user.locked_until > now():
        minutes = max(1, int((user.locked_until - now()).total_seconds() // 60) + 1)
        raise HTTPException(429, f"Too many failed attempts. Try again in {minutes} minutes.")
    if not await verify_password(user.password_hash, body.password):
        user.failed_logins += 1
        if user.failed_logins >= MAX_FAILED_LOGINS:
            user.failed_logins = 0
            user.locked_until = now() + LOCKOUT
        await session.commit()
        raise invalid
    if not user.is_active:
        raise invalid
    if password_needs_rehash(user.password_hash):
        user.password_hash = await hash_password(body.password)
    user.failed_logins = 0
    user.locked_until = None
    if user.verified_at is None:
        await issue_otp(session, user, "verify")
        await session.commit()
        raise HTTPException(403, "email_not_verified")
    await session.commit()
    set_session_cookie(response, user)
    return await user_out(session, user)


@router.post("/logout")
async def logout(response: Response) -> Message:
    clear_session_cookie(response)
    return Message(message="Logged out.")


@router.post("/logout-all")
async def logout_all(user: CurrentUser, session: SessionDep, response: Response) -> Message:
    user.token_version += 1
    await session.commit()
    clear_session_cookie(response)
    return Message(message="Logged out on all devices.")


@router.post(
    "/password/forgot",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit("forgot", per_ip=(10, 3600), per_email=(3, 3600)))],
)
async def forgot_password(body: EmailOnly, session: SessionDep) -> Message:
    user = await _user_by_email(session, body.email)
    if user is not None and user.is_active:
        await issue_otp(session, user, "reset")
        await session.commit()
    return Message(message=CHECK_EMAIL)


@router.post("/password/reset", dependencies=[Depends(limit("reset", per_ip=(30, 900)))])
async def reset_password(body: ResetRequest, session: SessionDep, response: Response) -> UserOut:
    _check_password_rules(body.email, body.new_password)
    user = await _user_by_email(session, body.email)
    if user is None:
        raise HTTPException(400, "This code has expired. Request a new one.")
    try:
        await consume_otp(session, user, "reset", body.code)
    except OTPError as exc:
        await session.commit()
        raise HTTPException(400, str(exc)) from None
    user.password_hash = await hash_password(body.new_password)
    user.token_version += 1  # sign out every other session
    user.failed_logins = 0
    user.locked_until = None
    if user.verified_at is None:
        # Receiving the code proves ownership of the address.
        user.verified_at = now()
        await _maybe_make_admin(session, user)
        session.add_all([Profile(user_id=user.id), UserSettings(user_id=user.id)])
    await session.commit()
    set_session_cookie(response, user)
    return await user_out(session, user)


@router.post("/password/change", dependencies=[Depends(limit("pw_change", per_user=(10, 3600)))])
async def change_password(
    body: ChangePasswordRequest, user: CurrentUser, session: SessionDep, response: Response
) -> Message:
    if not await verify_password(user.password_hash, body.current_password):
        raise HTTPException(400, "Your current password is incorrect.")
    _check_password_rules(user.email, body.new_password)
    user.password_hash = await hash_password(body.new_password)
    user.token_version += 1
    await session.commit()
    set_session_cookie(response, user)
    return Message(message="Password changed. Other devices have been signed out.")


@router.get("/me")
async def me(user: CurrentUser, session: SessionDep) -> UserOut:
    return await user_out(session, user)
