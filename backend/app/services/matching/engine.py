"""Score every open job for one student and keep the results in `matches`."""

import hashlib
import json
import logging
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.config import get_settings
from app.models import Job, Match, MatchRun, Preferences, Profile, Resume, User
from app.schemas.preferences import PreferencesData
from app.schemas.profile import ProfileFacts
from app.services import career
from app.services.llm import LLMError, LLMProvider, LLMQuotaError, is_shared
from app.services.matching import checkpoint
from app.services.matching.assess import assess
from app.services.matching.eligibility import check_eligibility
from app.services.matching.filters import BLOCKING_FLAGS, COLUMNS, column_reason, text_reason
from app.services.matching.keywords import KeywordResult, keyword_score

log = logging.getLogger(__name__)

LLM_PER_RUN = 25
LLM_PER_DAY = 80
LLM_MIN_KEYWORD_SCORE = 25
MAX_LLM_ERRORS = 3
MAX_JOB_AGE = timedelta(days=60)
# Raise this when scoring changes, so existing matches are scored again instead of kept.
SCORING_VERSION = 5


def profile_hash(facts: ProfileFacts, prefs: PreferencesData, resumes: list[Resume]) -> str:
    payload = json.dumps(
        [SCORING_VERSION, facts.model_dump(mode="json"), prefs.model_dump(mode="json"),
         sorted(str(r.id) for r in resumes)],
        sort_keys=True,
    )  # fmt: skip
    return hashlib.sha256(payload.encode()).hexdigest()


def keyword_reasons(kw: KeywordResult) -> dict[str, object]:
    strengths = [f"Matches your skills: {', '.join(kw.matched[:5])}"] if kw.matched else []
    if kw.role_similarity >= 70:
        strengths.append("Close to a role you're looking for")
    gaps = [f"Asks for: {', '.join(kw.missing[:5])}"] if kw.missing else []
    return {"summary": "", "strengths": strengths, "gaps": gaps, "matched_skills": kw.matched,
            "warnings": []}  # fmt: skip


async def _llm_used_today(session: AsyncSession, user_id: object, now: datetime) -> int:
    since = now - timedelta(days=1)
    total = await session.scalar(
        select(func.coalesce(func.sum(MatchRun.llm_scored), 0)).where(
            MatchRun.user_id == user_id, MatchRun.started_at > since
        )
    )
    return int(total or 0)


async def run_matching(
    session: AsyncSession, user: User, llm: LLMProvider | None, *, now: datetime | None = None
) -> MatchRun:
    now = now or datetime.now(UTC)
    run = MatchRun(user_id=user.id, started_at=now)
    session.add(run)
    prefs_row = await session.get(Preferences, user.id)
    profile = await session.get(Profile, user.id)
    prefs = PreferencesData.model_validate(prefs_row.data if prefs_row else {})
    facts = ProfileFacts.model_validate(profile.facts if profile else {})
    # Years of work decide which jobs fit; work them out from the resume if never set.
    prefs.experience_years = career.experience(prefs, facts)
    resumes = list(await session.scalars(select(Resume).where(Resume.user_id == user.id)))
    if not prefs.roles and not facts.skills:
        run.error = "Add the roles you want (Preferences) or your skills (Profile) first."
        run.finished_at = datetime.now(UTC)
        await session.commit()
        return run

    phash = profile_hash(facts, prefs, resumes)
    # Only ids and warning flags here: a full job (its description) is loaded only when it needs
    # scoring, so an hourly run over thousands of unchanged jobs stays small.
    rows = (
        await session.execute(
            select(Job.id, Job.flags, Job.first_seen).where(
                Job.status == "open",
                Job.duplicate_of.is_(None),
                func.coalesce(Job.posted_at, Job.first_seen) > now - MAX_JOB_AGE,
            )
        )
    ).all()
    open_flags: dict[uuid.UUID, list[Any]] = {job_id: flags for job_id, flags, _ in rows}
    first_seen: dict[uuid.UUID, datetime] = {job_id: seen for job_id, _, seen in rows}
    open_ids = set(open_flags)
    # Jobs without a match that were already checked for this profile were filtered out then.
    mark = await checkpoint.load(user.id, phash)
    since = mark.checked_at - checkpoint.SLACK if mark else None
    existing = {
        m.job_id: m for m in await session.scalars(select(Match).where(Match.user_id == user.id))
    }
    filtered: Counter[str] = Counter()  # this run's view, for the status page
    newly_filtered: Counter[str] = Counter(mark.filtered if mark else {})  # kept between runs
    passing: set[object] = set()
    unscored_ids: list[object] = []
    for job_id in open_ids:
        match = existing.get(job_id)
        if match is not None and match.profile_hash == phash:
            # The student's side is unchanged since this job passed hard_filter. A listing can
            # still be flagged as risky later (a harvest re-reads it), so check that cheaply.
            if any(flag in BLOCKING_FLAGS for flag in open_flags[job_id] or []):
                filtered["risky"] += 1
            else:
                passing.add(job_id)
        elif match is None and since is not None and first_seen[job_id] < since:
            continue  # checked at the last full check (or since) and filtered out then
        else:
            unscored_ids.append(job_id)

    budget = 0
    if llm is not None:
        per_day = LLM_PER_DAY
        if is_shared(llm):
            per_day = min(per_day, get_settings().shared_ai_matching_per_day)
        budget = max(0, min(LLM_PER_RUN, per_day - await _llm_used_today(session, user.id, now)))

    to_assess: list[tuple[Match, Job]] = []
    chunk_size = 500
    for i in range(0, len(unscored_ids), chunk_size):
        chunk = unscored_ids[i : i + chunk_size]
        # Short columns first: most jobs fail a check that needs no description (job type,
        # place, pay), and a first run reads thousands of jobs on a small server.
        keep = []
        for row in await session.execute(select(*COLUMNS).where(Job.id.in_(chunk))):
            if reason := column_reason(row, prefs):
                if mark is None or first_seen[row.id] >= mark.checked_at:
                    newly_filtered[reason] += 1
            else:
                keep.append(row.id)
        if not keep:
            continue
        jobs = list(
            await session.scalars(select(Job).options(defer(Job.raw)).where(Job.id.in_(keep)))
        )
        for job in jobs:
            reason = text_reason(job, prefs)
            if reason:
                # Jobs in the SLACK window were counted at the last check already.
                if mark is None or first_seen[job.id] >= mark.checked_at:
                    newly_filtered[reason] += 1
                session.expunge(job)
                continue
            passing.add(job.id)
            match = existing.get(job.id)
            kw = keyword_score(job, facts, prefs, resumes)
            if match is None:
                match = Match(user_id=user.id, job_id=job.id, decision="new")
                session.add(match)
            match.keyword_score = match.score = kw.score
            match.method, match.reasons = "keyword", keyword_reasons(kw)
            eligibility = check_eligibility(job.description, facts, prefs)
            match.reasons["eligibility"] = eligibility.to_dict()
            match.resume_id, match.profile_hash = kw.resume_id, phash
            warnings = [*job.flags, *(eligibility.notes if eligibility.status == "no" else [])]
            if warnings:
                match.reasons["warnings"] = warnings
            if budget > 0 and kw.score >= LLM_MIN_KEYWORD_SCORE:
                to_assess.append((match, job))
            else:
                session.expunge(job)
        if len(to_assess) > budget:
            to_assess.sort(key=lambda pair: pair[0].keyword_score, reverse=True)
            for _, dropped_job in to_assess[budget:]:
                session.expunge(dropped_job)
            to_assess = to_assess[:budget]

    # Open jobs that no longer pass the filters (preferences changed) drop out unless
    # shortlisted. Matches for closed jobs are kept as history; listings hide them.
    stale = [
        m.id
        for job_id, m in existing.items()
        if job_id in open_ids and job_id not in passing and m.decision != "shortlisted"
    ]
    if stale:
        await session.execute(delete(Match).where(Match.id.in_(stale)))

    if llm is not None and to_assess:
        candidates = sorted(to_assess, key=lambda pair: pair[0].keyword_score, reverse=True)[
            :budget
        ]
        errors = 0
        for match, job in candidates:
            try:
                result = await assess(llm, job, facts, prefs, resumes)
            except LLMError as exc:
                errors += 1
                run.error = str(exc)[:500]
                if errors >= MAX_LLM_ERRORS or isinstance(exc, LLMQuotaError):
                    break
                continue
            score = result.score if result.eligible else min(result.score, 30)
            warnings = list(match.reasons.get("warnings", []))
            if not result.eligible and result.eligibility_note:
                warnings.append(result.eligibility_note)
            match.score, match.method = score, f"llm:{llm.name}"
            match.reasons = {
                "summary": result.summary, "strengths": result.strengths[:4],
                "gaps": result.gaps[:4], "matched_skills": match.reasons.get("matched_skills", []),
                "warnings": warnings, "eligibility": match.reasons.get("eligibility"),
            }  # fmt: skip
            if 0 <= result.best_resume_index < len(resumes):
                match.resume_id = resumes[result.best_resume_index].id
            run.llm_scored += 1

    run.considered, run.passed = len(open_ids), len(passing)
    run.filtered = dict(filtered + newly_filtered)
    run.finished_at = datetime.now(UTC)
    await session.commit()
    # Only once the matches are saved: a job skipped later as "checked" must really have been.
    await checkpoint.save(user.id, phash, now, dict(newly_filtered), fresh=mark is None)
    return run
