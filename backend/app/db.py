import uuid
from collections.abc import AsyncIterator
from contextvars import ContextVar
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, MetaData, Uuid, event, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, SessionTransaction, mapped_column
from sqlalchemy.pool import NullPool

from app.config import get_settings

# Stable constraint names so Alembic autogenerate produces deterministic migrations.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

# JSONB on Postgres, plain JSON elsewhere.
JSONType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map = {dict[str, Any]: JSONType, list[Any]: JSONType}


class UUIDPk:
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


_settings = get_settings()
# Tests run each case on a fresh event loop, so pooled connections can't be reused there.
engine = (
    create_async_engine(_settings.database_url, poolclass=NullPool)
    if _settings.env == "test"
    else create_async_engine(
        _settings.database_url,
        pool_pre_ping=True,
        pool_size=_settings.db_pool_size,
        max_overflow=_settings.db_max_overflow,
    )
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


# The current request's session, so a slow wait inside the request can hand its connection back.
_request_session: ContextVar[AsyncSession | None] = ContextVar("request_session", default=None)


@event.listens_for(Session, "after_flush")
def _mark_written(session: Session, _flush_context: object) -> None:
    session.info["wrote"] = True


@event.listens_for(Session, "after_transaction_end")
def _clear_written(session: Session, transaction: SessionTransaction) -> None:
    if transaction.parent is None:
        session.info.pop("wrote", None)


async def release_idle_connection() -> None:
    """Return the request's database connection to the pool before a slow wait, such as an AI call
    (up to a minute), if the request has only read so far. Otherwise a few students tailoring at
    once would hold every connection and stall everyone else's pages. Loaded objects stay usable
    (`expire_on_commit=False`); the next query opens a new transaction. A request that has written
    keeps its transaction, so nothing half-done is ever committed."""
    session = _request_session.get()
    if session is None or not session.in_transaction():
        return
    if session.new or session.dirty or session.deleted or session.info.get("wrote"):
        return
    await session.commit()


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        _request_session.set(session)
        yield session
