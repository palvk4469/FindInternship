import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin, UUIDPk


# Word search over descriptions; services/search.py builds the same expression, with C++, C# and
# .NET spelled as words so the index can find them.
DESCRIPTION_SEARCH = (
    "to_tsvector('simple'::regconfig, translate(replace(replace(replace("
    "lower(left(description, 10000)), 'c++', ' cplusplus'), 'c#', ' csharp'), "
    "'.net', ' dotnet'), '/.', '  '))"
)


class Job(UUIDPk, TimestampMixin, Base):
    """A listing from one source. The same opening on several sites is linked by `duplicate_of`
    (pointing at the root listing), so it's matched and applied to only once."""

    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_jobs_source_external_id"),
        Index("ix_jobs_status_posted", "status", "posted_at"),
        # Word search over descriptions (services/search.py keeps the same expression).
        Index(
            "ix_jobs_description_search",
            text(DESCRIPTION_SEARCH),
            postgresql_using="gin",
        ),
    )

    source: Mapped[str] = mapped_column(String(40), index=True)
    board: Mapped[str] = mapped_column(String(100), default="")  # ATS board token, if any
    external_id: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(String(1000))
    apply_url: Mapped[str] = mapped_column(String(1000), default="")
    apply_key: Mapped[str] = mapped_column(String(1000), default="", index=True)  # normalized
    # email | ats_form | portal | external
    apply_kind: Mapped[str] = mapped_column(String(20), default="external")

    company: Mapped[str] = mapped_column(String(300))
    company_norm: Mapped[str] = mapped_column(String(300), index=True)
    role: Mapped[str] = mapped_column(String(300))
    role_norm: Mapped[str] = mapped_column(String(300))
    location: Mapped[str] = mapped_column(String(500), default="")
    city: Mapped[str] = mapped_column(String(100), default="")
    workplace: Mapped[str] = mapped_column(String(20), default="unknown")  # remote|hybrid|onsite
    job_type: Mapped[str] = mapped_column(String(20), default="full_time", index=True)
    # intern | entry | mid | senior | lead, or "" when the listing doesn't say (normalize.level_of)
    level: Mapped[str] = mapped_column(String(10), default="", server_default="", index=True)
    min_years: Mapped[int | None] = mapped_column(Integer, index=True)  # years of experience asked
    stipend_text: Mapped[str] = mapped_column(String(200), default="")
    stipend_min: Mapped[int | None] = mapped_column(Integer)  # INR per month
    stipend_max: Mapped[int | None] = mapped_column(Integer)
    duration_months: Mapped[int | None] = mapped_column(Integer)
    skills: Mapped[list[Any]] = mapped_column(default=list)
    description: Mapped[str] = mapped_column(Text, default="")
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    flags: Mapped[list[Any]] = mapped_column(default=list)  # scam / quality warnings

    status: Mapped[str] = mapped_column(String(20), default="open")  # open|closed|expired
    canonical_key: Mapped[str] = mapped_column(String(700), index=True)
    duplicate_of: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="SET NULL"), index=True
    )
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    missed_runs: Mapped[int] = mapped_column(Integer, default=0)
    raw: Mapped[dict[str, Any]] = mapped_column(default=dict)


class CompanyBoard(UUIDPk, TimestampMixin, Base):
    """A company careers board on a public ATS API (Greenhouse, Lever, Ashby)."""

    __tablename__ = "company_boards"
    __table_args__ = (
        UniqueConstraint("provider", "token", name="uq_company_boards_provider_token"),
    )

    provider: Mapped[str] = mapped_column(String(20))
    token: Mapped[str] = mapped_column(String(100))
    company: Mapped[str] = mapped_column(String(200))
    enabled: Mapped[bool] = mapped_column(default=True)
    job_count: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str] = mapped_column(String(500), default="")


class SourceState(Base):
    __tablename__ = "source_state"

    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)
    paused_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str] = mapped_column(String(500), default="")


class HarvestRun(UUIDPk, Base):
    __tablename__ = "harvest_runs"

    source: Mapped[str] = mapped_column(String(40), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="running")  # ok|partial|failed|blocked
    found: Mapped[int] = mapped_column(Integer, default=0)
    new: Mapped[int] = mapped_column(Integer, default=0)
    updated: Mapped[int] = mapped_column(Integer, default=0)
    duplicates: Mapped[int] = mapped_column(Integer, default=0)
    closed: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
