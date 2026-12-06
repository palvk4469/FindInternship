import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin, UUIDPk


class Match(UUIDPk, TimestampMixin, Base):
    """How well one (root) job fits one student. Only jobs that pass the hard filters get a row."""

    __tablename__ = "matches"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_matches_user_job"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    score: Mapped[int] = mapped_column(Integer)
    keyword_score: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(30))  # keyword | llm:<provider>
    # {"summary": str, "strengths": [..], "gaps": [..], "matched_skills": [..], "warnings": [..]}
    reasons: Mapped[dict[str, Any]] = mapped_column(default=dict)
    resume_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("resumes.id", ondelete="SET NULL")
    )
    # new | shortlisted | dismissed
    decision: Mapped[str] = mapped_column(String(20), default="new")
    feedback: Mapped[str] = mapped_column(String(12), default="")  # useful | not_useful | ""
    # Hash of the facts + preferences the score was computed from; a change triggers a rescore.
    profile_hash: Mapped[str] = mapped_column(String(64))
    picked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # daily picks


class MatchRun(UUIDPk, Base):
    __tablename__ = "match_runs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    considered: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[int] = mapped_column(Integer, default=0)
    llm_scored: Mapped[int] = mapped_column(Integer, default=0)
    filtered: Mapped[dict[str, Any]] = mapped_column(default=dict)  # reason -> count
    error: Mapped[str] = mapped_column(Text, default="")


class TailoredResume(UUIDPk, TimestampMixin, Base):
    __tablename__ = "tailored_resumes"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_tailored_resumes_user_job"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    method: Mapped[str] = mapped_column(String(30))  # basic | llm:<provider>
    content: Mapped[dict[str, Any]] = mapped_column(default=dict)  # TailoredContent
    cover_letter: Mapped[str] = mapped_column(Text, default="")
    guard_report: Mapped[dict[str, Any]] = mapped_column(default=dict)
    pdf_path: Mapped[str] = mapped_column(String(500), default="")
    facts_hash: Mapped[str] = mapped_column(String(64))
