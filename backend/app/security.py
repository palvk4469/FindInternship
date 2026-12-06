"""Password hashing, session tokens, one-time codes and at-rest encryption."""

import asyncio
import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings

# OWASP's recommended Argon2id settings (19 MiB, 2 passes, 1 lane). The library default of 64 MiB
# took up to 2 s on a 1 GB server and pushed it into swap; hashes made with it still verify.
_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
# At most two hashes at once: a burst of sign-ins would otherwise need 19 MiB each together and
# push a small server into swap, slowing everyone. The rest wait their turn (tens of ms each).
_HASH_SLOTS = 2
_hash_lock: asyncio.Semaphore | None = None


def _slots() -> asyncio.Semaphore:
    global _hash_lock
    if _hash_lock is None:
        _hash_lock = asyncio.Semaphore(_HASH_SLOTS)
    return _hash_lock


SESSION_COOKIE = "fi_session"
SESSION_TTL = timedelta(days=30)
_JWT_ALG = "HS256"


async def hash_password(password: str) -> str:
    """In a thread: hashing takes tens of milliseconds and would stall every other request."""
    async with _slots():
        return await asyncio.to_thread(_hasher.hash, password)


def _verify(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


async def verify_password(password_hash: str, password: str) -> bool:
    async with _slots():
        return await asyncio.to_thread(_verify, password_hash, password)


def password_needs_rehash(password_hash: str) -> bool:
    """True for hashes made with older settings, so login can quietly upgrade them."""
    try:
        return _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return False


# A real hash to verify against when the user doesn't exist, so login timing doesn't leak
# whether an email is registered.
DUMMY_PASSWORD_HASH = _hasher.hash(secrets.token_urlsafe(16))


def create_session_token(user_id: uuid.UUID, token_version: int) -> str:
    now = datetime.now(UTC)
    payload = {"sub": str(user_id), "ver": token_version, "iat": now, "exp": now + SESSION_TTL}
    return jwt.encode(payload, get_settings().secret_key, algorithm=_JWT_ALG)


def decode_session_token(token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(token, get_settings().secret_key, algorithms=[_JWT_ALG])
    except jwt.PyJWTError:
        return None


def create_signed_token(purpose: str, data: dict[str, Any], ttl: timedelta) -> str:
    """Short-lived signed token for links in emails (e.g. "mark as applied")."""
    now = datetime.now(UTC)
    payload = {"purpose": purpose, "data": data, "iat": now, "exp": now + ttl}
    return jwt.encode(payload, get_settings().secret_key, algorithm=_JWT_ALG)


def decode_signed_token(token: str, purpose: str) -> dict[str, Any] | None:
    payload = decode_session_token(token)
    if not payload or payload.get("purpose") != purpose:
        return None
    data = payload.get("data")
    return data if isinstance(data, dict) else None


def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(code: str) -> str:
    key = get_settings().secret_key.encode()
    return hmac.new(key, code.encode(), hashlib.sha256).hexdigest()


def otp_matches(code: str, code_hash: str) -> bool:
    return hmac.compare_digest(hash_otp(code), code_hash)


def _fernet() -> Fernet:
    settings = get_settings()
    key = settings.encryption_key
    if not key or key == "change-me":
        # Dev/test convenience only: derive a key from SECRET_KEY. Prod refuses to start
        # without ENCRYPTION_KEY (see Settings._check_secrets).
        digest = hashlib.sha256(("enc:" + settings.secret_key).encode()).digest()
        key = base64.urlsafe_b64encode(digest).decode()
    return Fernet(key.encode())


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode() if value else ""


def decrypt_secret(token: str) -> str:
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        return ""
