import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UUIDPk

# What a student finds most in the way right now, from the in-app question.
TOPICS = (
    "too_few_jobs",
    "no_replies",
    "matches_off",
    "stale_listings",
    "slow_or_confusing",
    "something_else",
)


class Feedback(UUIDPk, Base):
    """A student's answer to the short in-app feedback question. Read by admins only."""

    __tablename__ = "feedback"

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    topic: Mapped[str] = mapped_column(String(32), index=True)
    note: Mapped[str] = mapped_column(String(1000), default="")
    page: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
