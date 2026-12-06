from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

ProviderChoice = Literal["", "gemini", "openai", "anthropic", "groq", "openrouter", "ollama"]


class SettingsOut(BaseModel):
    timezone: str
    llm_provider: str
    llm_model: str
    llm_key_set: bool
    llm_server_default: str
    llm_available: bool
    shared_ai_limit: int = 0
    shared_ai_used: int = 0
    shared_ai_exhausted: bool = False
    using_own_key: bool = False
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password_set: bool
    smtp_starttls: bool
    smtp_from_name: str
    smtp_verified: bool
    digest_enabled: bool
    alerts_enabled: bool
    alerts_email: bool
    telegram_available: bool  # this server has a Telegram bot configured
    telegram_connected: bool
    imap_enabled: bool
    imap_host: str  # what's used: the one set, or the one worked out from the SMTP host
    imap_port: int
    imap_checked_at: datetime | None
    imap_error: str
    picks_enabled: bool
    picks_hour: int


class SettingsUpdate(BaseModel):
    """Omitted fields are left unchanged. Send `""` for a secret to clear it."""

    model_config = ConfigDict(extra="forbid")

    timezone: str | None = Field(default=None, max_length=64)
    llm_provider: ProviderChoice | None = None
    llm_model: str | None = Field(default=None, max_length=100)
    llm_api_key: str | None = Field(default=None, max_length=500)
    smtp_host: str | None = Field(default=None, max_length=255)
    smtp_port: int | None = Field(default=None, ge=1, le=65535)
    smtp_username: EmailStr | Literal[""] | None = None
    smtp_password: str | None = Field(default=None, max_length=500)
    smtp_starttls: bool | None = None
    smtp_from_name: str | None = Field(default=None, max_length=200)
    digest_enabled: bool | None = None
    alerts_enabled: bool | None = None
    alerts_email: bool | None = None
    imap_enabled: bool | None = None
    imap_host: str | None = Field(default=None, max_length=255)
    imap_port: int | None = Field(default=None, ge=1, le=65535)
    picks_enabled: bool | None = None
    picks_hour: int | None = Field(default=None, ge=0, le=23)


class TelegramLink(BaseModel):
    url: str
