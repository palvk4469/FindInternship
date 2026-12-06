import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin


class UserSettings(TimestampMixin, Base):
    """Per-user integrations. Secret columns hold Fernet ciphertext, never plaintext."""

    __tablename__ = "user_settings"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")

    llm_provider: Mapped[str] = mapped_column(String(20), default="")  # "" = server default
    llm_model: Mapped[str] = mapped_column(String(100), default="")
    llm_api_key_enc: Mapped[str] = mapped_column(Text, default="")

    smtp_host: Mapped[str] = mapped_column(String(255), default="")
    smtp_port: Mapped[int] = mapped_column(Integer, default=587)
    smtp_username: Mapped[str] = mapped_column(String(320), default="")
    smtp_password_enc: Mapped[str] = mapped_column(Text, default="")
    smtp_starttls: Mapped[bool] = mapped_column(default=True)
    smtp_from_name: Mapped[str] = mapped_column(String(200), default="")
    smtp_verified: Mapped[bool] = mapped_column(default=False)

    digest_enabled: Mapped[bool] = mapped_column(default=True)
    last_digest_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Instant alerts for new jobs from followed companies, saved searches and strong matches.
    alerts_enabled: Mapped[bool] = mapped_column(default=True)
    alerts_email: Mapped[bool] = mapped_column(default=True)
    last_alert_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    telegram_chat_id: Mapped[str] = mapped_column(String(40), default="")
    telegram_link_hash: Mapped[str] = mapped_column(String(64), default="")  # sha256 of the code
    telegram_link_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When the student last opened the Jobs page, to mark what's new since.
    jobs_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # An email the student wrote, so outreach drafts sound like them (optional).
    voice_sample: Mapped[str] = mapped_column(Text, default="")
    # Problems a week the student wants to solve across coding platforms (Practice page).
    weekly_solve_goal: Mapped[int | None] = mapped_column(default=None)
    # Reply tracking: read-only IMAP with the same app password, to notice answers to emails
    # FindIntern sent (see services/mail/imap.py).
    imap_enabled: Mapped[bool] = mapped_column(default=False)
    imap_host: Mapped[str] = mapped_column(String(255), default="")  # "" = from the SMTP host
    imap_port: Mapped[int] = mapped_column(Integer, default=993)
    imap_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    imap_error: Mapped[str] = mapped_column(String(500), default="")
    # Daily picks on Telegram, at this local hour (the student's timezone).
    picks_enabled: Mapped[bool] = mapped_column(default=True)
    picks_hour: Mapped[int] = mapped_column(default=9)
    last_picks_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
