"""Link the same opening across sites (and reposts) so it's applied to only once.

Each group of duplicates has one *root* (`duplicate_of IS NULL`); every other listing points
at it. Matching, in order of confidence:
1. the same normalized apply link (for email links, only with a similar role);
2. the same canonical key (company + role + city);
3. same company, compatible city and job type, and near-identical role (fuzzy ≥ 92).

Within a single ATS board, identical titles are usually *different* requisitions, so those
are only merged on an identical apply link.
"""

import uuid

from rapidfuzz import fuzz
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.models import Job

FUZZY_THRESHOLD = 92
# Listings whose candidates are loaded with one query: one query per listing took minutes for a
# big board source over a slow link (the offload worker is ~120 ms from the database).
CHUNK = 500
MAX_CANDIDATES = 100
_BOARD_SOURCES = {"greenhouse", "lever", "ashby"}


def _cities_compatible(a: str, b: str) -> bool:
    return a == b or not a or not b or "remote" in (a, b)


def is_duplicate(job: Job, other: Job) -> bool:
    same_link = bool(job.apply_key) and job.apply_key == other.apply_key
    if same_link and not job.apply_key.startswith("mailto:"):
        return True
    if same_link:
        # One recruiter's inbox often takes applications for several different roles.
        return fuzz.token_set_ratio(job.role_norm, other.role_norm) >= 80
    if job.source == other.source and job.source in _BOARD_SOURCES:
        return False
    if job.job_type != other.job_type:
        return False
    if job.canonical_key == other.canonical_key:
        return True
    return (
        job.company_norm == other.company_norm
        and _cities_compatible(job.city, other.city)
        and fuzz.token_set_ratio(job.role_norm, other.role_norm) >= FUZZY_THRESHOLD
    )


async def link_duplicates(session: AsyncSession, jobs: list[Job]) -> int:
    """Attach each job to an existing root if it duplicates one. Returns links made."""
    linked = 0
    ordered = sorted(jobs, key=lambda j: j.first_seen)
    for start in range(0, len(ordered), CHUNK):
        chunk = [j for j in ordered[start : start + CHUNK] if j.status == "open"]
        if not chunk:
            continue
        conditions = [
            Job.canonical_key.in_({j.canonical_key for j in chunk}),
            Job.company_norm.in_({j.company_norm for j in chunk}),
        ]
        if apply_keys := {j.apply_key for j in chunk if j.apply_key}:
            conditions.append(Job.apply_key.in_(apply_keys))
        # Every root any listing in the chunk could join. They are the session's own objects, so
        # links made below (and groups moved under a new root) show in this list straight away.
        pool = list(
            await session.scalars(
                select(Job)
                .options(defer(Job.description), defer(Job.raw))
                .where(Job.status == "open", Job.duplicate_of.is_(None))
                .where(or_(*conditions))
                .order_by(Job.first_seen)
            )
        )
        for job in chunk:
            candidates = [
                c
                for c in pool
                if c.id != job.id
                and c.status == "open"
                and c.duplicate_of is None
                and (
                    c.canonical_key == job.canonical_key
                    or c.company_norm == job.company_norm
                    or (job.apply_key and c.apply_key == job.apply_key)
                )
            ][:MAX_CANDIDATES]
            root = next((c for c in candidates if is_duplicate(job, c)), None)
            if root is None or job.duplicate_of == root.id:
                continue
            if root.first_seen > job.first_seen:
                continue  # the older listing stays root; it will claim this one when processed
            if job.duplicate_of is None:
                # job may itself have been a root; move its group under the new root
                await session.execute(
                    update(Job).where(Job.duplicate_of == job.id).values(duplicate_of=root.id)
                )
            job.duplicate_of = root.id
            linked += 1
    return linked


async def promote_orphans(session: AsyncSession, closed_root_ids: list[uuid.UUID]) -> None:
    """When a root listing closes, its oldest open duplicate becomes the new root."""
    for root_id in closed_root_ids:
        dups = list(
            await session.scalars(
                select(Job)
                .where(Job.duplicate_of == root_id, Job.status == "open")
                .order_by(Job.first_seen)
            )
        )
        if not dups:
            continue
        new_root, rest = dups[0], dups[1:]
        new_root.duplicate_of = None
        for d in rest:
            d.duplicate_of = new_root.id
