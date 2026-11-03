from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LLMProvider = Literal["gemini", "openai", "anthropic", "groq", "ollama"]


class Settings(BaseSettings):
    """Process-wide settings loaded from the environment / `.env`.

    Per-user overrides (LLM provider, personal SMTP, caps) live in the database.
    """

    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    env: Literal["dev", "test", "prod"] = "dev"
    secret_key: str = "change-me"  # noqa: S105  (rejected in prod by _check_secrets)
    encryption_key: str = ""
    app_url: str = "http://localhost:3000"
    api_url: str = "http://localhost:8000"
    timezone: str = "Asia/Kolkata"

    database_url: str = "postgresql+psycopg://findintern:findintern@localhost:5432/findintern"
    redis_url: str = "redis://localhost:6379/0"
    storage_dir: str = "./data"

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = False
    smtp_from: str = "FindIntern <no-reply@findintern.local>"

    llm_provider: LLMProvider = "gemini"
    gemini_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    groq_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"

    # Extra hosts the form browser may open, beyond the built-in ATS list (tests use 127.0.0.1).
    form_hosts_extra: list[str] = Field(default_factory=list)

    # Hosted mode controls.
    signups_open: bool = True
    allowed_email_domains: list[str] = Field(default_factory=list)  # e.g. ["nitap.ac.in"]
    trust_proxy: bool = False  # read client IPs from X-Forwarded-For (behind Caddy/nginx)
    log_format: Literal["text", "json"] = "text"
    max_request_bytes: int = 10 * 1024 * 1024

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    @model_validator(mode="after")
    def _check_secrets(self) -> "Settings":
        if self.env == "prod" and (self.secret_key in ("", "change-me") or not self.encryption_key):
            raise ValueError("SECRET_KEY and ENCRYPTION_KEY must be set in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
