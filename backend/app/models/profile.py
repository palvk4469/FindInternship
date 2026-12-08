import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin


class Profile(TimestampMixin, Base):
    """Contact details plus `facts`: the student-confirmed source of truth for tailoring."""

    __tablename__ = "profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str] = mapped_column(String(200), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    location: Mapped[str] = mapped_column(String(200), default="")
    links: Mapped[dict[str, Any]] = mapped_column(default=dict)
    work_authorization: Mapped[str] = mapped_column(String(200), default="")
    availability: Mapped[str] = mapped_column(String(200), default="")
    expected_stipend: Mapped[int | None] = mapped_column(Integer)  # ₹ per month
    # For people already working: yearly CTC in rupees, and days of notice.
    current_ctc: Mapped[int | None] = mapped_column(Integer)
    expected_ctc: Mapped[int | None] = mapped_column(Integer)
    notice_period_days: Mapped[int | None] = mapped_column(Integer)
    facts: Mapped[dict[str, Any]] = mapped_column(default=dict)
    facts_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Preferences(TimestampMixin, Base):
    __tablename__ = "preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    data: Mapped[dict[str, Any]] = mapped_column(default=dict)
