import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UUIDPk


class Watch(UUIDPk, Base):
    """A company the student follows, or a saved search. New jobs that fit one are sent to the
    student right away (see `services/alerts.py`)."""

    __tablename__ = "watches"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    company: Mapped[str] = mapped_column(String(300), default="")  # as shown
    company_norm: Mapped[str] = mapped_column(String(300), default="")
    query: Mapped[str] = mapped_column(String(200), default="")
    # job_type, workplace, paid_only, min_stipend: the same filters as the Jobs page.
    filters: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AlertLog(Base):
    """Which jobs a student has already been alerted about, so each is sent at most once."""

    __tablename__ = "alert_log"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True
    )
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class BoardSuggestion(UUIDPk, Base):
    """A company a student would like FindIntern to track. Admins review them on Sources."""

    __tablename__ = "board_suggestions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    company: Mapped[str] = mapped_column(String(200))
    company_norm: Mapped[str] = mapped_column(String(200), index=True)
    url: Mapped[str] = mapped_column(String(500), default="")  # their careers page, if known
    status: Mapped[str] = mapped_column(String(20), default="new")  # new | added | dismissed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProgramReminder(Base):
    """A student asked to be told when a program's applications are about to open."""

    __tablename__ = "program_reminders"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    program_id: Mapped[str] = mapped_column(String(60), primary_key=True)
    last_sent: Mapped[str] = mapped_column(String(7), default="")  # "YYYY-MM" of the opening
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CompanyOpening(Base):
    """How many internships a company posted each month. Kept apart from `jobs`, which are
    deleted some months after they close, so FindIntern can tell students when a company
    usually hires interns."""

    __tablename__ = "company_openings"

    company_norm: Mapped[str] = mapped_column(String(300), primary_key=True)
    month: Mapped[date] = mapped_column(Date, primary_key=True)  # first day of the month
    company: Mapped[str] = mapped_column(String(300))
    internships: Mapped[int] = mapped_column(Integer, default=0)
