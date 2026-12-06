import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UUIDPk


class CompanyContact(UUIDPk, Base):
    """An email address a company published for hiring: in a job listing, or in its own post in
    Hacker News' "Who is hiring?" thread. Never guessed, never verified by probing, never taken
    from LinkedIn. Addresses a student adds themselves are private to that student (`owner_id`).
    """

    __tablename__ = "company_contacts"

    company: Mapped[str] = mapped_column(String(200))
    company_norm: Mapped[str] = mapped_column(String(200), index=True)
    email: Mapped[str] = mapped_column(String(320), index=True)  # lowercase
    name: Mapped[str] = mapped_column(String(200), default="")
    title: Mapped[str] = mapped_column(String(200), default="")
    kind: Mapped[str] = mapped_column(String(20), default="role")  # role (jobs@…) | person
    source: Mapped[str] = mapped_column(String(20))  # job | hn | student
    source_url: Mapped[str] = mapped_column(String(1000), default="")  # where it was published
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, default=None
    )
    found_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    free_mail: Mapped[bool] = mapped_column(Boolean, default=False)  # gmail.com and the like


class ContactOptOut(Base):
    """Someone asked FindIntern never to show or email their address. Only a hash is kept."""

    __tablename__ = "contact_opt_outs"

    email_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
