from functools import lru_cache
from typing import Literal, get_args

from cryptography.fernet import Fernet
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LLMProvider = Literal["gemini", "openai", "anthropic", "groq", "openrouter", "ollama"]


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
    # Emails a day your SMTP provider allows (Brevo free: 300); 0 = no limit. Alerts, summaries
    # and reminders stop at 80% of it, so sign-up codes and password resets can still go out.
    system_email_daily_limit: int = 0
    # A second account (another provider, such as Resend or Zoho) for system mail. Used when the
    # first one fails, and first once the first one's daily allowance is used up. Empty = none.
    smtp_fallback_host: str = ""
    smtp_fallback_port: int = 587
    smtp_fallback_user: str = ""
    smtp_fallback_password: str = ""
    smtp_fallback_starttls: bool = True
    smtp_fallback_from: str = ""  # empty = SMTP_FROM; must be a sender the provider has verified
    system_email_fallback_daily_limit: int = 0  # its own allowance; 0 = no limit

    llm_provider: LLMProvider = "gemini"
    # Optional providers for the server's shared key, tried in order when the one before is busy
    # or its free quota runs out (e.g. LLM_PROVIDER=groq, LLM_FALLBACK_PROVIDER=gemini,openrouter).
    # Never used for students' own keys.
    llm_fallback_provider: str = ""
    gemini_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    openrouter_model: str = ""
    # The Gemini model for the server's shared key; empty = the built-in default (which falls back
    # to the lite model when busy). Set it to a lite model to skip waiting on a busy one.
    gemini_model: str = ""
    # Optional: the shared provider that scores matches first (e.g. gemini), so background scoring
    # doesn't use the per-minute allowance of LLM_PROVIDER that students' tailoring waits on.
    llm_matching_provider: str = ""
    # Scoring makes many AI calls per student. Turn this off when a shared key has a small quota:
    # matches then use keyword scoring unless the student has added their own key.
    shared_ai_matching: bool = True
    # With the shared key, AI scores at most this many of a student's best matches a day (their
    # own key allows more). Keeps the shared quota for tailoring while matches still get AI notes.
    shared_ai_matching_per_day: int = 15
    # Daily calls a student without their own key may make using the server's shared AI key.
    # 0 = unlimited. Non-AI features (job browsing, tracker, Practice, Referrals) never count.
    shared_ai_daily_limit: int = 25
    ollama_base_url: str = "http://localhost:11434"

    # Optional Telegram bot for instant job alerts. Create one with @BotFather; leave empty to
    # send alerts by email only.
    telegram_bot_token: str = ""
    telegram_bot_username: str = ""  # without the @

    # Optional Google OAuth 2.0 ("Continue with Google" on /login and /signup). Leave blank for
    # standalone email + OTP auth with zero external accounts.
    google_client_id: str = ""
    google_client_secret: str = ""

    # Optional Bearer token protecting internal /metrics scraping (Prometheus / Grafana Cloud).
    metrics_token: str = ""

    # Extra hosts the form browser may open, beyond the built-in ATS list (tests use 127.0.0.1).
    form_hosts_extra: list[str] = Field(default_factory=list)

    # Hosted mode controls.
    signups_open: bool = True
    # A read-only list of open jobs that visitors can browse before signing up (/internships).
    public_jobs: bool = True
    # Read public funding news and the HN "Who is hiring?" thread for hiring signals.
    signals: bool = True
    # LeetCode stats come from the student's browser extension by default. This turns on a daily
    # server-side read of LeetCode's unofficial GraphQL API, which its robots.txt disallows.
    leetcode_server_sync: bool = False
    max_users: int = 0  # verified accounts this server accepts; 0 means no limit
    operator_contact: str = ""  # shown publicly when this copy is hosted for other people
    worker_max_jobs: int = 2  # background jobs at once; each form read runs a browser
    # "offload" for a worker on a second machine that takes the heavy, file-free jobs
    # (harvests, board mining, hiring signals) off the main server while it is online.
    worker_role: Literal["main", "offload"] = "main"
    # When the main worker has to harvest by itself (no offload worker online), run the hourly
    # job boards at most this often, so a small server stays quick for students. 0 = as usual.
    solo_harvest_every_hours: int = Field(default=0, ge=0, le=24)
    # Keep the main server for the site alone: heavy background jobs (harvests, board mining,
    # hiring signals, mail sync, coding profiles) run only on the offload worker. While it is
    # offline they wait for it instead of running here. Off by default, for single-server setups.
    offload_only: bool = False
    # Database connections per process. Each one is a Postgres process of 10-25 MB, so a small
    # server keeps these low (docker-compose.small.yml): async requests share a few connections.
    db_pool_size: int = 5
    db_max_overflow: int = 10
    allowed_email_domains: list[str] = Field(default_factory=list)  # empty: every address
    # The accounts that are admins, comma-separated. Empty: the first account to verify its email.
    admin_email: str = ""
    # Student mail settings may point at private addresses (default: everywhere but prod).
    allow_private_smtp: bool | None = None
    trust_proxy: bool = False  # read client IPs from X-Forwarded-For (behind Caddy/nginx)
    log_format: Literal["text", "json"] = "text"
    max_request_bytes: int = 10 * 1024 * 1024

    cors_origins: list[str] = Field(default_factory=list)  # besides APP_URL

    @model_validator(mode="after")
    def _check_fallbacks(self) -> "Settings":
        names = set(llm_fallbacks(self))
        if self.llm_matching_provider:
            names.add(self.llm_matching_provider)
        unknown = names - set(get_args(LLMProvider))
        if unknown:
            raise ValueError(f"LLM_FALLBACK_PROVIDER has unknown providers: {sorted(unknown)}")
        return self

    @model_validator(mode="after")
    def _check_secrets(self) -> "Settings":
        if self.env != "prod":
            return self
        problems = []
        if self.secret_key == "change-me" or len(self.secret_key) < 32:  # noqa: S105
            problems.append("SECRET_KEY must be a random value of at least 32 characters")
        try:
            Fernet(self.encryption_key.encode())
        except ValueError:
            problems.append("ENCRYPTION_KEY must be a Fernet key")
        if ":findintern@" in self.database_url:
            problems.append("POSTGRES_PASSWORD must not be the default")
        if not self.app_url.startswith("https://"):
            problems.append("APP_URL must start with https:// (session cookies are Secure)")
        if problems:
            raise ValueError("Unsafe production settings: " + "; ".join(problems))
        return self


def llm_fallbacks(settings: "Settings | None" = None) -> list[str]:
    """LLM_FALLBACK_PROVIDER as an ordered list of provider names, without repeats."""
    raw = (settings or get_settings()).llm_fallback_provider
    names = [n.strip().lower() for n in raw.split(",") if n.strip()]
    return list(dict.fromkeys(names))


def admin_emails() -> set[str]:
    """ADMIN_EMAIL as a set of lowercase addresses."""
    return {e.strip().lower() for e in get_settings().admin_email.split(",") if e.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
