import hashlib
import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Cookie, Depends, Header, HTTPException, Response, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import SessionLocal, get_session
from app.models import PersonalToken, User
from app.security import SESSION_COOKIE, SESSION_TTL, create_session_token, decode_session_token

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def set_session_cookie(response: Response, user: User) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(user.id, user.token_version),
        max_age=int(SESSION_TTL.total_seconds()),
        httponly=True,
        secure=get_settings().app_url.startswith("https://"),
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")


log = logging.getLogger(__name__)


async def _current_user(
    session: SessionDep,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")
    payload = decode_session_token(token) if token else None
    if not payload or "sub" not in payload:
        raise unauthorized
    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError:
        raise unauthorized from None
    user = await session.get(User, user_id)
    if user is None or not user.is_active or payload.get("ver") != user.token_version:
        raise unauthorized
    await _touch_last_seen(user)
    return user


SEEN_EVERY = timedelta(hours=12)


async def _touch_last_seen(user: User) -> None:
    """Record activity, at most twice a day. A separate short session, so a failure here can
    never affect the request itself."""
    now = datetime.now(UTC)
    if user.last_seen_at and now - user.last_seen_at < SEEN_EVERY:
        return
    try:
        async with SessionLocal() as session:
            await session.execute(update(User).where(User.id == user.id).values(last_seen_at=now))
            await session.commit()
        user.last_seen_at = now
    except Exception:  # noqa: BLE001
        log.warning("couldn't record last_seen_at", exc_info=True)


async def _verified_user(user: Annotated[User, Depends(_current_user)]) -> User:
    if user.verified_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "email_not_verified")
    return user


async def _admin_user(user: Annotated[User, Depends(_verified_user)]) -> User:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This is only available to admins.")
    return user


CurrentUser = Annotated[User, Depends(_current_user)]
VerifiedUser = Annotated[User, Depends(_verified_user)]
AdminUser = Annotated[User, Depends(_admin_user)]


async def _optional_user(
    session: SessionDep,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> User | None:
    payload = decode_session_token(token) if token else None
    if not payload or "sub" not in payload:
        return None
    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError:
        return None
    user = await session.get(User, user_id)
    if user is None or not user.is_active or payload.get("ver") != user.token_version:
        return None
    return user


OptionalUser = Annotated[User | None, Depends(_optional_user)]


TOKEN_PREFIX = "fi_"  # noqa: S105  (a public marker, not a secret)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def _token_user(session: SessionDep, authorization: Annotated[str, Header()] = "") -> User:
    """The browser extension authenticates with a personal access token."""
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Invalid or revoked token. Create a new one in Settings."
    )
    token = authorization.removeprefix("Bearer ").strip()
    if not token.startswith(TOKEN_PREFIX):
        raise unauthorized
    row = await session.scalar(
        select(PersonalToken).where(PersonalToken.token_hash == hash_token(token))
    )
    if row is None or row.revoked_at is not None:
        raise unauthorized
    user = await session.get(User, row.user_id)
    if user is None or not user.is_active or user.verified_at is None:
        raise unauthorized
    now = datetime.now(UTC)
    if row.last_used_at is None or row.last_used_at < now - timedelta(minutes=5):
        row.last_used_at = now
        await session.commit()
    return user


TokenUser = Annotated[User, Depends(_token_user)]
