import aiosmtplib
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.config import get_settings
from app.deps import SessionDep, VerifiedUser
from app.models import UserSettings
from app.netguard import TargetRefused, check_personal_smtp
from app.ratelimit import limit
from app.schemas.auth import Message
from app.schemas.settings import SettingsOut, SettingsUpdate
from app.security import encrypt_secret
from app.services.llm import LLMError, get_llm
from app.services.mail import OutgoingEmail, render, send_email
from app.services.mail.sender import explain_smtp_error, personal_smtp

router = APIRouter(prefix="/settings", tags=["settings"])

_SMTP_FIELDS = {"smtp_host", "smtp_port", "smtp_username", "smtp_password", "smtp_starttls"}


async def get_user_settings(session: SessionDep, user_id: object) -> UserSettings:
    row = await session.get(UserSettings, user_id)
    if row is None:
        row = UserSettings(user_id=user_id)
        session.add(row)
        await session.flush()
    return row


def settings_out(row: UserSettings) -> SettingsOut:
    return SettingsOut(
        timezone=row.timezone,
        llm_provider=row.llm_provider,
        llm_model=row.llm_model,
        llm_key_set=bool(row.llm_api_key_enc),
        llm_server_default=get_settings().llm_provider,
        llm_available=get_llm(row) is not None,
        smtp_host=row.smtp_host,
        smtp_port=row.smtp_port,
        smtp_username=row.smtp_username,
        smtp_password_set=bool(row.smtp_password_enc),
        smtp_starttls=row.smtp_starttls,
        smtp_from_name=row.smtp_from_name,
        smtp_verified=row.smtp_verified,
        digest_enabled=row.digest_enabled,
    )


@router.get("")
async def read_settings(user: VerifiedUser, session: SessionDep) -> SettingsOut:
    row = await get_user_settings(session, user.id)
    await session.commit()
    return settings_out(row)


@router.put("")
async def update_settings(
    body: SettingsUpdate, user: VerifiedUser, session: SessionDep
) -> SettingsOut:
    row = await get_user_settings(session, user.id)
    changes = body.model_dump(exclude_unset=True)
    if "llm_api_key" in changes:
        row.llm_api_key_enc = encrypt_secret((changes.pop("llm_api_key") or "").strip())
    if "smtp_password" in changes:
        # Gmail shows app passwords in groups of four; spaces aren't part of the password.
        password = (changes.pop("smtp_password") or "").replace(" ", "")
        row.smtp_password_enc = encrypt_secret(password)
        row.smtp_verified = False
    if _SMTP_FIELDS & changes.keys():
        row.smtp_verified = False
    if "llm_provider" in changes and changes["llm_provider"] != row.llm_provider:
        row.llm_model = ""  # model names don't carry across providers
    for key, value in changes.items():
        setattr(row, key, value.strip() if isinstance(value, str) else value)
    await session.commit()
    return settings_out(row)


@router.post("/smtp/test", dependencies=[Depends(limit("smtp_test", per_user=(10, 3600)))])
async def test_smtp(user: VerifiedUser, session: SessionDep) -> Message:
    row = await get_user_settings(session, user.id)
    config = personal_smtp(row)
    if config is None:
        raise HTTPException(400, "Fill in the mail server, address and password first.")
    try:
        await check_personal_smtp(config.host, config.port, tls=config.starttls or config.use_tls)
    except TargetRefused as exc:
        row.smtp_verified = False
        await session.commit()
        raise HTTPException(400, str(exc)) from None
    text, html = render("smtp_test", address=row.smtp_username)
    try:
        await send_email(
            session,
            OutgoingEmail(
                to=row.smtp_username,
                subject="FindIntern can send email for you",
                text=text,
                html=html,
            ),
            kind="smtp_test",
            user_id=user.id,
            config=config,
            raise_on_error=True,
        )
    except (aiosmtplib.SMTPException, OSError) as exc:
        row.smtp_verified = False
        await session.commit()
        raise HTTPException(400, explain_smtp_error(exc, config)) from None
    row.smtp_verified = True
    await session.commit()
    return Message(message=f"Test email sent to {row.smtp_username}. Check your inbox.")


class _Ping(BaseModel):
    ok: bool


@router.post("/llm/test", dependencies=[Depends(limit("llm_test", per_user=(10, 3600)))])
async def test_llm(user: VerifiedUser, session: SessionDep) -> Message:
    llm = get_llm(await get_user_settings(session, user.id))
    if llm is None:
        raise HTTPException(400, "No AI provider is configured. Add an API key first.")
    try:
        result = await llm.generate_json(
            system="You are a health check.", prompt='Reply with {"ok": true}.', schema=_Ping
        )
    except LLMError as exc:
        raise HTTPException(502, str(exc)) from None
    if not result.ok:
        raise HTTPException(502, "The AI responded, but not as expected.")
    return Message(message=f"Connected to {llm.name} ({llm.model}).")
