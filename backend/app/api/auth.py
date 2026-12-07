"""Sign-up, email verification, login and password reset.

Responses to sign-up, resend and forgot-password are identical whether or not the email is
registered, so the API can't be used to discover who has an account.
"""

import hmac
import re
import secrets
from datetime import timedelta
from typing import Any
from urllib.parse import quote, urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select

from app.config import admin_emails, get_settings
from app.deps import CurrentUser, SessionDep, clear_session_cookie, set_session_cookie
from app.models import PersonalToken, Preferences, Profile, Resume, User, UserSettings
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
    create_signed_token,
    decode_signed_token,
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.services.auth import OTPError, consume_otp, issue_otp, now
from app.services.llm import has_own_llm, llm_available
from app.services.mail import OutgoingEmail, render, send_email

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILED_LOGINS = 5
LOCKOUT = timedelta(minutes=15)
CHECK_EMAIL = "If that address can be used, we've sent it a 6-digit code."
OAUTH_PASSWORD_SENTINEL = "!oauth"  # noqa: S105
GOOGLE_STATE_COOKIE = "fi_oauth_state"
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
# Same-site paths only: no "//host", no backslashes, and no whitespace or control characters
# (browsers drop tabs and newlines, so "/\t/evil.com" would become "//evil.com").
_SAFE_NEXT = re.compile(r"^/(?![/\\])[^\\\s\x00-\x1f\x7f]*\Z")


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
    has_extension = (
        await session.scalar(
            select(func.count()).where(
                PersonalToken.user_id == user.id, PersonalToken.revoked_at.is_(None)
            )
        )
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
            "llm": llm_available(settings),
        },
        own_llm=has_own_llm(settings),
        has_extension=has_extension > 0,
    )


@router.post(
    "/signup",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit("signup", per_ip=(60, 3600), per_email=(3, 3600)))],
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


@router.post("/verify", dependencies=[Depends(limit("verify", per_ip=(120, 900)))])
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
    """The accounts in ADMIN_EMAIL (comma-separated) if set, and only those: removing an address
    takes admin away at that account's next sign-in. Otherwise the first person to verify an
    account on a fresh install."""
    configured = admin_emails()
    if configured:
        user.is_admin = user.email.lower() in configured
        return
    has_admin = await session.scalar(select(func.count()).where(User.is_admin.is_(True)))
    if not has_admin:
        user.is_admin = True


@router.post(
    "/resend",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit("resend", per_ip=(40, 3600), per_email=(5, 3600)))],
)
async def resend(body: EmailOnly, session: SessionDep) -> Message:
    user = await _user_by_email(session, body.email)
    if user is not None and user.verified_at is None:
        await issue_otp(session, user, "verify")
        await session.commit()
    return Message(message=CHECK_EMAIL)


@router.post(
    "/login", dependencies=[Depends(limit("login", per_ip=(120, 900), per_email=(15, 900)))]
)
async def login(body: Credentials, session: SessionDep, response: Response) -> UserOut:
    invalid = HTTPException(401, "Incorrect email or password.")
    user = await _user_by_email(session, body.email)
    if user is None or user.password_hash.startswith("!"):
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
    await _maybe_make_admin(session, user)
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
    dependencies=[Depends(limit("forgot", per_ip=(40, 3600), per_email=(3, 3600)))],
)
async def forgot_password(body: EmailOnly, session: SessionDep) -> Message:
    user = await _user_by_email(session, body.email)
    if user is not None and user.is_active:
        await issue_otp(session, user, "reset")
        await session.commit()
    return Message(message=CHECK_EMAIL)


@router.post("/password/reset", dependencies=[Depends(limit("reset", per_ip=(120, 900)))])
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


def _google_enabled() -> bool:
    config = get_settings()
    return bool(config.google_client_id and config.google_client_secret)


def _google_redirect_uri() -> str:
    return f"{get_settings().app_url.rstrip('/')}/api/auth/google/callback"


def _safe_next(raw: str | None) -> str:
    return raw if raw and _SAFE_NEXT.match(raw) else "/dashboard"


def _oauth_error_redirect(message: str) -> RedirectResponse:
    response = RedirectResponse(f"/login?error={quote(message, safe='')}", status_code=302)
    response.delete_cookie(GOOGLE_STATE_COOKIE, path="/api/auth/google")
    return response


async def _exchange_google_code(code: str, redirect_uri: str) -> dict[str, Any]:
    config = get_settings()
    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": config.google_client_id,
                "client_secret": config.google_client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
    res.raise_for_status()
    payload = res.json()
    if not isinstance(payload, dict) or not payload.get("access_token"):
        raise ValueError("Missing access_token in Google token response")
    return payload


async def _fetch_google_userinfo(access_token: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
    res.raise_for_status()
    payload = res.json()
    if not isinstance(payload, dict):
        raise ValueError("Invalid Google userinfo payload")
    return payload


@router.get("/providers")
async def auth_providers(response: Response) -> dict[str, bool]:
    response.headers["Cache-Control"] = "public, max-age=60"
    return {"google": _google_enabled()}


@router.get(
    "/google/start",
    dependencies=[Depends(limit("google_start", per_ip=(150, 900)))],
)
async def google_start(next: str = "/dashboard") -> RedirectResponse:
    if not _google_enabled():
        raise HTTPException(404, "Google sign-in is not configured on this server.")
    config = get_settings()
    nonce = secrets.token_urlsafe(24)
    safe_next = _safe_next(next)
    state = create_signed_token(
        "google_oauth",
        {"nonce": nonce, "next": safe_next},
        timedelta(minutes=10),
    )
    params = urlencode(
        {
            "client_id": config.google_client_id,
            "redirect_uri": _google_redirect_uri(),
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    response = RedirectResponse(f"{GOOGLE_AUTH_URL}?{params}", status_code=302)
    response.set_cookie(
        GOOGLE_STATE_COOKIE,
        nonce,
        httponly=True,
        samesite="lax",
        secure=config.env == "prod",
        max_age=600,
        path="/api/auth/google",
    )
    return response


@router.get(
    "/google/callback",
    dependencies=[Depends(limit("google_callback", per_ip=(150, 900)))],
)
async def google_callback(
    request: Request,
    session: SessionDep,
    code: str = "",
    state: str = "",
    error: str = "",
) -> RedirectResponse:
    if not _google_enabled():
        raise HTTPException(404, "Google sign-in is not configured on this server.")
    if error:
        return _oauth_error_redirect("Google sign-in was cancelled.")

    cookie_nonce = request.cookies.get(GOOGLE_STATE_COOKIE, "")
    payload = decode_signed_token(state, "google_oauth") if state else None
    if (
        not cookie_nonce
        or not payload
        or not hmac.compare_digest(cookie_nonce, str(payload.get("nonce", "")))
    ):
        return _oauth_error_redirect("Sign-in session expired. Please try again.")
    if not code:
        return _oauth_error_redirect("Missing authorization code from Google.")

    try:
        tokens = await _exchange_google_code(code, _google_redirect_uri())
        info = await _fetch_google_userinfo(str(tokens["access_token"]))
    except (httpx.HTTPError, ValueError):
        return _oauth_error_redirect("Could not verify your Google account right now.")

    email = str(info.get("email") or "").strip().lower()
    if not email or info.get("email_verified") is not True:
        return _oauth_error_redirect("Google did not provide a verified email address.")

    config = get_settings()
    domain = email.rpartition("@")[2]
    if config.allowed_email_domains and domain not in config.allowed_email_domains:
        allowed = ", ".join(f"@{d}" for d in config.allowed_email_domains)
        return _oauth_error_redirect(
            f"Sign-in on this FindIntern is limited to {allowed} addresses."
        )

    full_name = str(info.get("name") or "").strip()[:120]
    user = await _user_by_email(session, email)
    if user is not None:
        if not user.is_active:
            return _oauth_error_redirect("This account has been deactivated.")
        user.failed_logins = 0
        user.locked_until = None
        if user.verified_at is None:
            # Someone else may have started this sign-up with the address and a password of their
            # choosing. Google proved who owns the address, so drop that password and sessions.
            user.password_hash = OAUTH_PASSWORD_SENTINEL
            user.token_version += 1
            user.verified_at = now()
        await _maybe_make_admin(session, user)
        profile = await session.get(Profile, user.id)
        if profile is None:
            session.add(Profile(user_id=user.id, full_name=full_name))
        elif full_name and not profile.full_name:
            profile.full_name = full_name
        if await session.get(UserSettings, user.id) is None:
            session.add(UserSettings(user_id=user.id))
    else:
        if not config.signups_open and await session.scalar(select(func.count()).select_from(User)):
            return _oauth_error_redirect("Sign-ups are closed on this FindIntern.")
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
            return _oauth_error_redirect("This FindIntern is full for now.")
        user = User(email=email, password_hash=OAUTH_PASSWORD_SENTINEL, verified_at=now())
        session.add(user)
        await session.flush()
        await _maybe_make_admin(session, user)
        session.add_all(
            [
                Profile(user_id=user.id, full_name=full_name),
                UserSettings(user_id=user.id),
            ]
        )

    await session.commit()
    out = await user_out(session, user)
    # Onboarding is only for students with nothing to match on yet; email and an AI key are
    # optional and offered where they are needed.
    started = out.onboarding["resumes"] or out.onboarding["preferences"]
    dest = _safe_next(str(payload.get("next") or "")) if started else "/onboarding"
    response = RedirectResponse(dest, status_code=302)
    set_session_cookie(response, user)
    response.delete_cookie(GOOGLE_STATE_COOKIE, path="/api/auth/google")
    return response
