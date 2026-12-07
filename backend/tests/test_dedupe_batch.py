"""Duplicate linking loads candidates per batch, not per listing (the offload worker is far away)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import event

from app.db import SessionLocal, engine
from app.models import Job
from app.services.dedupe import link_duplicates
from tests.matching_helpers import make_job


async def test_links_a_batch_with_one_query_and_keeps_the_oldest_root() -> None:
    t = datetime.now(UTC) - timedelta(days=1)
    async with SessionLocal() as s:
        root = make_job(source="internshala", external_id="r", canonical_key="acme|backend|blr",
                        first_seen=t)  # fmt: skip
        other = make_job(source="internshala", external_id="o", company="Other Co",
                         canonical_key="other|design|blr", role="Design Intern", first_seen=t)  # fmt: skip
        s.add_all([root, other])
        await s.flush()
        fresh = [
            make_job(
                source="lever",
                external_id=f"n{i}",
                canonical_key="acme|backend|blr",
                first_seen=t + timedelta(minutes=i + 1),
            )  # fmt: skip
            for i in range(30)
        ]
        unrelated = make_job(source="lever", external_id="u", company="Zeta", role="Sales Intern",
                             canonical_key="zeta|sales|del", first_seen=t + timedelta(hours=1))  # fmt: skip
        s.add_all([*fresh, unrelated])
        await s.flush()

        selects: list[str] = []

        def count(conn, cursor, statement, *args):  # type: ignore[no-untyped-def]
            if statement.lstrip().upper().startswith("SELECT"):
                selects.append(statement)

        event.listen(engine.sync_engine, "before_cursor_execute", count)
        try:
            linked = await link_duplicates(s, [*reversed(fresh), unrelated])
        finally:
            event.remove(engine.sync_engine, "before_cursor_execute", count)

        assert linked == 30
        assert len(selects) == 1  # 31 listings, one query for their candidates
        assert all(j.duplicate_of == root.id for j in fresh)  # the oldest listing stays the root
        assert unrelated.duplicate_of is None and other.duplicate_of is None
        assert isinstance(root, Job) and root.duplicate_of is None
        await s.rollback()
