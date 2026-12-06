import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin, UUIDPk

ACTIVE = ("draft", "queued", "sending", "sent")


class Outreach(UUIDPk, TimestampMixin, Base):
    """A short personal email from a student to someone at a company: about a posted role, or
    because the company just raised money or posted in a hiring thread. Written from the student's
    confirmed facts, checked for quality, and sent from their own mailbox only when they say so.
    One active outreach per company."""

    __tablename__ = "outreach"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    company: Mapped[str] = mapped_column(String(200))
    company_norm: Mapped[str] = mapped_column(String(200), index=True)
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="SET NULL"), default=None
    )
    signal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("company_signals.id", ondelete="SET NULL"), default=None
    )
    to_address: Mapped[str] = mapped_column(String(320), default="")
    to_name: Mapped[str] = mapped_column(String(200), default="")
    subject: Mapped[str] = mapped_column(String(300), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    # Where each claim came from: [{"kind": "fact" | "signal" | "job", "label": ..., "url": ...}]
    evidence: Mapped[list[Any]] = mapped_column(default=list)
    quality: Mapped[int] = mapped_column(Integer, default=0)  # 0–100, see services/outreach
    quality_notes: Mapped[list[Any]] = mapped_column(default=list)
    method: Mapped[str] = mapped_column(String(40), default="template")  # template | llm:<name>
    attachment_path: Mapped[str] = mapped_column(String(500), default="")
    # draft | queued | sending | sent | replied | failed | closed
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    error: Mapped[str] = mapped_column(String(1000), default="")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    message_id: Mapped[str] = mapped_column(String(300), default="")
    # The thread so far (our Message-IDs, oldest first), so follow-ups land in the same thread.
    thread_refs: Mapped[list[Any]] = mapped_column(default=list)
    followups_sent: Mapped[int] = mapped_column(Integer, default=0)
    # The next follow-up: "" (none) | ready (waiting for the student) | queued (approved)
    followup_status: Mapped[str] = mapped_column(String(20), default="")
    followup_body: Mapped[str] = mapped_column(Text, default="")
    followup_scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    auto_followup: Mapped[bool] = mapped_column(Boolean, default=False)
    next_followup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reply_kind: Mapped[str] = mapped_column(String(20), default="")
