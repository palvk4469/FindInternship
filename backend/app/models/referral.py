import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin, UUIDPk

STATUSES = ("new", "asked", "referred", "applied", "declined", "closed")


class ReferralLead(UUIDPk, TimestampMixin, Base):
    """Someone who might refer the student: usually a LinkedIn "my team is hiring, DM me" post
    the student pasted, or a tracked job they want an insider for. FindIntern never fetches
    LinkedIn; it parses what the student pasted and drafts a message they copy and send."""

    __tablename__ = "referral_leads"
    __table_args__ = (
        Index("ix_referral_leads_user_status", "user_id", "status"),
        Index("ix_referral_leads_user_company", "user_id", "company_norm"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    company: Mapped[str] = mapped_column(String(200), default="")
    company_norm: Mapped[str] = mapped_column(String(200), default="")
    role: Mapped[str] = mapped_column(String(200), default="")
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="SET NULL"), default=None
    )
    post_url: Mapped[str] = mapped_column(String(500), default="")
    post_text: Mapped[str] = mapped_column(Text, default="")
    poster_name: Mapped[str] = mapped_column(String(200), default="")
    poster_headline: Mapped[str] = mapped_column(String(300), default="")
    contact_email: Mapped[str] = mapped_column(String(320), default="")
    apply_url: Mapped[str] = mapped_column(String(1000), default="")
    deadline: Mapped[str] = mapped_column(String(60), default="")  # as written in the post
    # The drafted request: a short connection note and a longer direct message.
    note: Mapped[str] = mapped_column(String(400), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    method: Mapped[str] = mapped_column(String(40), default="")  # template | llm:<name>
    evidence: Mapped[list[Any]] = mapped_column(default=list)
    status: Mapped[str] = mapped_column(String(20), default="new")
    follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str] = mapped_column(Text, default="")
