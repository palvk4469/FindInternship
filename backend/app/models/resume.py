import uuid
from typing import Any

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin, UUIDPk


class Resume(UUIDPk, TimestampMixin, Base):
    __tablename__ = "resumes"
    __table_args__ = (UniqueConstraint("user_id", "sha256", name="uq_resumes_user_sha256"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    label: Mapped[str] = mapped_column(String(100))
    filename: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(500))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    text: Mapped[str] = mapped_column(Text, default="")
    tags: Mapped[list[Any]] = mapped_column(default=list)
    # Facts extracted from this resume, before the student merges them into their profile.
    extracted: Mapped[dict[str, Any]] = mapped_column(default=dict)
    # uploaded | reading (a scan, being read by the worker) | extracted | needs_review | failed
    status: Mapped[str] = mapped_column(String(20), default="uploaded")
    error: Mapped[str] = mapped_column(String(500), default="")
