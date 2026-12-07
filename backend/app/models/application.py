import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin, UUIDPk

# preparing    FindIntern is reading the application form (form channel)
# ready        prepared; waiting for the student to press Send / Submit (review mode)
# queued       will be sent at `scheduled_at`
# submitting   being sent right now. Set *before* sending, so a crash is never retried blindly.
# submitted    sent / applied (by FindIntern or marked by the student)
# needs_action the student has to do something (apply on a site, verify, fix email settings)
# skipped      the student (or a safety rule) decided not to apply
# failed       sending failed permanently
# withdrawn    the student withdrew after applying
STATUSES = (
    "preparing",
    "ready",
    "queued",
    "submitting",
    "submitted",
    "needs_action",
    "skipped",
    "failed",
    "withdrawn",
)
OPEN_STATUSES = ("preparing", "ready", "queued", "submitting", "needs_action")


class Application(UUIDPk, TimestampMixin, Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_applications_user_job"),
        Index("ix_applications_status_scheduled", "status", "scheduled_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    match_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("matches.id", ondelete="SET NULL")
    )
    company_norm: Mapped[str] = mapped_column(String(300), index=True)
    source: Mapped[str] = mapped_column(String(40))
    channel: Mapped[str] = mapped_column(String(20))  # email | form | handoff
    status: Mapped[str] = mapped_column(String(20), index=True)
    auto: Mapped[bool] = mapped_column(default=False)  # created by auto mode
    to_address: Mapped[str] = mapped_column(String(320), default="")
    subject: Mapped[str] = mapped_column(String(300), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    attachment_path: Mapped[str] = mapped_column(String(500), default="")
    action_reason: Mapped[str] = mapped_column(String(500), default="")
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    message_id: Mapped[str] = mapped_column(String(300), default="")
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reply_kind: Mapped[str] = mapped_column(String(20), default="")  # positive | negative | neutral
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(String(1000), default="")
    # Form channel: the application form's questions and FindIntern's prepared answers.
    form_url: Mapped[str] = mapped_column(String(1000), default="")
    form_plan: Mapped[list[Any]] = mapped_column(default=list)
    # True when the form is protected against bots: the student submits it themselves.
    student_submits: Mapped[bool] = mapped_column(default=False)
    screenshot_path: Mapped[str] = mapped_column(String(500), default="")
    # What came of it, as the student reports it: "" | interview | offer | accepted | rejected.
    result: Mapped[str] = mapped_column(String(20), default="", server_default="", index=True)
    result_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ApplicationEvent(UUIDPk, Base):
    __tablename__ = "application_events"

    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    from_status: Mapped[str] = mapped_column(String(20), default="")
    to_status: Mapped[str] = mapped_column(String(20))
    actor: Mapped[str] = mapped_column(String(20))  # system | student
    note: Mapped[str] = mapped_column(String(1000), default="")
    data: Mapped[dict[str, Any]] = mapped_column(default=dict)


class SavedAnswer(UUIDPk, TimestampMixin, Base):
    """Answers the student gave to form questions, reused on later forms."""

    __tablename__ = "saved_answers"
    __table_args__ = (
        UniqueConstraint("user_id", "question_key", name="uq_saved_answers_user_key"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    question_key: Mapped[str] = mapped_column(String(300))
    question: Mapped[str] = mapped_column(String(1000))
    answer: Mapped[str] = mapped_column(Text)
