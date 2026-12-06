from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UUIDPk


class CompanySignal(UUIDPk, Base):
    """A public sign that a company is hiring or about to: a funding round in the news, or a
    post in Hacker News' monthly "Who is hiring?" thread. Only the headline (or the post's first
    line), the link and when it was published are kept; see `services/signals/`."""

    __tablename__ = "company_signals"

    company: Mapped[str] = mapped_column(String(200))
    company_norm: Mapped[str] = mapped_column(String(200), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # funding | hiring
    title: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(String(1000), unique=True)
    source: Mapped[str] = mapped_column(String(40))  # inc42, yourstory, techcrunch, hn
    amount: Mapped[str] = mapped_column(String(60), default="")  # "$3B", "₹40 Cr"
    # Hiring posts: location, remote, student-friendly, and the post text (for contacts later).
    details: Mapped[dict[str, Any]] = mapped_column(default=dict)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    found_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
