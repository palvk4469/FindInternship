import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UUIDPk


class SupportAction(UUIDPk, Base):
    """A voluntary support action a student logged: a star, a share, a contribution or a tip.

    Tips are self-reported and unverified, so their amounts are shown only to the student who
    logged them. Rows go with the account when it is deleted.
    """

    __tablename__ = "support_actions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    supporter_name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(32), index=True)
    channel: Mapped[str] = mapped_column(String(32), default="")
    purpose: Mapped[str] = mapped_column(String(32), default="general")
    amount_inr: Mapped[int | None] = mapped_column(Integer)
    milestone: Mapped[str] = mapped_column(String(60), default="")
    note: Mapped[str] = mapped_column(String(280), default="")
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
