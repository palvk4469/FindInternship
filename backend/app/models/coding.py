import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin, UUIDPk

PLATFORMS = ("codeforces", "atcoder", "leetcode")


class CodingProfile(UUIDPk, TimestampMixin, Base):
    """A student's competitive-programming handle and the stats last read from the platform.
    Only numbers the platform reported are stored; a verified profile can become a resume fact."""

    __tablename__ = "coding_profiles"
    __table_args__ = (UniqueConstraint("user_id", "platform"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    platform: Mapped[str] = mapped_column(String(20))  # codeforces | atcoder | leetcode
    handle: Mapped[str] = mapped_column(String(60))
    # Proving the handle is theirs (see services/coding/verify.py).
    verify_code: Mapped[str] = mapped_column(String(40), default="")
    verify_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rating: Mapped[int | None] = mapped_column(Integer)
    max_rating: Mapped[int | None] = mapped_column(Integer)
    rank: Mapped[str] = mapped_column(String(60), default="")
    solved_total: Mapped[int] = mapped_column(Integer, default=0)
    solved_by: Mapped[dict[str, Any]] = mapped_column(default=dict)  # difficulty bucket -> count
    tags: Mapped[dict[str, Any]] = mapped_column(default=dict)  # topic -> problems solved
    contests: Mapped[int] = mapped_column(Integer, default=0)
    last_contest_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    activity: Mapped[dict[str, Any]] = mapped_column(default=dict)  # "YYYY-MM-DD" -> accepted
    # AtCoder is read incrementally: the problems solved so far and the newest submission seen.
    solved_ids: Mapped[list[Any]] = mapped_column(default=list)
    cursor: Mapped[int] = mapped_column(Integer, default=0)
    target_rating: Mapped[int | None] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(20), default="api")  # api | extension
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sync_error: Mapped[str] = mapped_column(String(300), default="")


class CodingSnapshot(Base):
    """One point a day per profile, for the rating and solved-count trend lines."""

    __tablename__ = "coding_snapshots"

    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("coding_profiles.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    rating: Mapped[int | None] = mapped_column(Integer)
    solved_total: Mapped[int] = mapped_column(Integer, default=0)
