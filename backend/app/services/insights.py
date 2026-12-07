"""The admin's view of how FindIntern is doing: who uses it, where students drop off, what it
helped with, what students got out of it, the job supply, and what is failing.

Counts only: no student's resume, letters or messages are read here. The sign-up list shows
email addresses so an admin can answer a support request.
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import Date, cast, distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import admin_emails
from app.models import (
    Application,
    CompanyBoard,
    EmailLog,
    HarvestRun,
    Job,
    Match,
    Outreach,
    PlatformReview,
    Profile,
    Resume,
    SourceState,
    TailoredResume,
    User,
    UserSettings,
)
from app.sources import SOURCES

DAYS = 30
SUBMITTED = ("submitted", "replied")


async def _count(session: AsyncSession, stmt: Any) -> int:
    return int(await session.scalar(stmt) or 0)


async def _users_with(session: AsyncSession, column: Any, *where: Any) -> int:
    return await _count(session, select(func.count(distinct(column))).where(*where))


def _series(rows: list[tuple[date, int]], today: date) -> list[dict[str, Any]]:
    by_day = dict(rows)
    return [
        {"day": (d := today - timedelta(days=i)).isoformat(), "count": int(by_day.get(d, 0))}
        for i in range(DAYS - 1, -1, -1)
    ]


async def _daily(session: AsyncSession, column: Any, since: datetime, *where: Any) -> list[Any]:
    day = cast(func.timezone("UTC", column), Date)
    rows = await session.execute(
        select(day, func.count()).where(column >= since, *where).group_by(day)
    )
    return [(d, n) for d, n in rows.all()]


def _iso(moment: datetime | None) -> str | None:
    return moment.isoformat() if moment else None


async def students(session: AsyncSession, now: datetime) -> dict[str, Any]:
    async def joined(days: int) -> int:
        return await _count(
            session, select(func.count()).where(User.created_at > now - timedelta(days=days))
        )

    async def seen(days: int) -> int:
        return await _count(
            session, select(func.count()).where(User.last_seen_at > now - timedelta(days=days))
        )

    return {
        "total": await _count(session, select(func.count()).select_from(User)),
        "verified": await _count(
            session, select(func.count()).where(User.verified_at.is_not(None))
        ),
        "new_today": await joined(1),
        "new_7d": await joined(7),
        "new_30d": await joined(30),
        "active_today": await seen(1),
        "active_7d": await seen(7),
        "active_30d": await seen(30),
        "own_ai_key": await _count(
            session, select(func.count()).where(UserSettings.llm_api_key_enc != "")
        ),
        "own_mailbox": await _count(
            session, select(func.count()).where(UserSettings.smtp_host != "")
        ),
        "signups_by_day": _series(
            await _daily(session, User.created_at, now - timedelta(days=DAYS)), now.date()
        ),
    }


async def funnel(session: AsyncSession) -> list[dict[str, Any]]:
    """How far students get, in order. Each step counts students who reached it."""
    steps = [
        ("Signed up", await _count(session, select(func.count()).select_from(User))),
        ("Verified email", await _count(
            session, select(func.count()).where(User.verified_at.is_not(None)))),
        ("Uploaded a resume", await _users_with(session, Resume.user_id)),
        ("Confirmed profile facts", await _count(
            session, select(func.count()).where(Profile.facts_confirmed_at.is_not(None)))),
        ("Got matches", await _users_with(session, Match.user_id)),
        ("Tailored a resume", await _users_with(session, TailoredResume.user_id)),
        ("Applied", await _users_with(
            session, Application.user_id, Application.status.in_(SUBMITTED))),
        ("Got a reply", await _users_with(
            session, Application.user_id, Application.status == "replied")),
        ("Got an interview", await _users_with(
            session, Application.user_id,
            Application.result.in_(("interview", "offer", "accepted")))),
        ("Got an offer", await _users_with(
            session, Application.user_id, Application.result.in_(("offer", "accepted")))),
    ]  # fmt: skip
    return [{"step": name, "students": n} for name, n in steps]


async def help_given(session: AsyncSession) -> dict[str, Any]:
    return {
        "matches": await _count(session, select(func.count()).select_from(Match)),
        "tailored_resumes": await _count(session, select(func.count()).select_from(TailoredResume)),
        "applications_sent": await _count(
            session, select(func.count()).where(Application.status.in_(SUBMITTED))
        ),
        "outreach_sent": await _count(
            session, select(func.count()).where(Outreach.status.in_(("sent", "replied")))
        ),
        "alerts_sent": await _count(
            session,
            select(func.count()).where(
                EmailLog.kind.in_(("alert", "digest")), EmailLog.status == "sent"
            ),
        ),
    }


async def outcomes(session: AsyncSession) -> dict[str, Any]:
    results = dict(
        (await session.execute(
            select(Application.result, func.count())
            .where(Application.result != "").group_by(Application.result)
        )).all()
    )  # fmt: skip
    replies = dict(
        (await session.execute(
            select(Application.reply_kind, func.count())
            .where(Application.reply_kind != "").group_by(Application.reply_kind)
        )).all()
    )  # fmt: skip
    outreach_replies = await _count(
        session, select(func.count()).where(Outreach.reply_kind == "positive")
    )
    review_offers = await _count(
        session, select(func.count()).where(PlatformReview.outcome_tag == "Landed offer")
    )
    return {
        "interviews": int(results.get("interview", 0)),
        "offers": int(results.get("offer", 0)) + int(results.get("accepted", 0)),
        "accepted": int(results.get("accepted", 0)),
        "rejected": int(results.get("rejected", 0)),
        "positive_replies": int(replies.get("positive", 0)) + outreach_replies,
        "replies": sum(int(n) for n in replies.values()),
        "offers_in_reviews": review_offers,
    }


async def jobs(session: AsyncSession, now: datetime) -> dict[str, Any]:
    open_jobs = Job.status == "open"
    root = Job.duplicate_of.is_(None)
    by_source = dict(
        (await session.execute(
            select(Job.source, func.count()).where(open_jobs, root).group_by(Job.source)
        )).all()
    )  # fmt: skip
    states = {s.name: s for s in await session.scalars(select(SourceState))}
    boards = dict(
        (await session.execute(
            select(CompanyBoard.provider, func.count())
            .where(CompanyBoard.enabled).group_by(CompanyBoard.provider)
        )).all()
    )  # fmt: skip
    sources = []
    for name, src in SOURCES.items():
        st = states.get(name)
        enabled = st.enabled if st else src.enabled_by_default
        sources.append({
            "name": name,
            "display_name": src.display_name,
            "enabled": enabled,
            "open_jobs": int(by_source.get(name, 0)),
            "boards": int(boards.get(name, 0)),
            "last_success_at": _iso(st.last_success_at) if st else None,
            "paused_until": st.paused_until.isoformat()
            if st and st.paused_until and st.paused_until > now else None,
            "last_error": st.last_error if st else "",
        })  # fmt: skip
    return {
        "open": await _count(session, select(func.count()).where(open_jobs, root)),
        "open_internships": await _count(
            session, select(func.count()).where(open_jobs, root, Job.job_type == "internship")
        ),
        "companies": await _count(
            session, select(func.count(distinct(Job.company_norm))).where(open_jobs, root)
        ),
        "new_24h": await _count(
            session, select(func.count()).where(root, Job.first_seen > now - timedelta(days=1))
        ),
        "new_7d": await _count(
            session, select(func.count()).where(root, Job.first_seen > now - timedelta(days=7))
        ),
        "sources": sources,
        "new_by_day": _series(
            await _daily(session, Job.first_seen, now - timedelta(days=DAYS), root), now.date()
        ),
    }


async def failures(session: AsyncSession, now: datetime) -> dict[str, Any]:
    day_ago, week_ago = now - timedelta(days=1), now - timedelta(days=7)
    email = dict(
        (await session.execute(
            select(EmailLog.kind, func.count())
            .where(EmailLog.status == "failed", EmailLog.created_at > day_ago)
            .group_by(EmailLog.kind)
        )).all()
    )  # fmt: skip
    failed_apps = await session.execute(
        select(Application.error, func.count())
        .where(Application.status == "failed", Application.updated_at > week_ago)
        .group_by(Application.error)
        .order_by(func.count().desc())
        .limit(5)
    )
    harvests = await session.scalars(
        select(HarvestRun)
        .where(HarvestRun.status.in_(("failed", "blocked", "partial")),
               HarvestRun.started_at > week_ago)
        .order_by(HarvestRun.started_at.desc())
        .limit(8)
    )  # fmt: skip
    broken_boards = await session.scalars(
        select(CompanyBoard)
        .where(CompanyBoard.enabled, CompanyBoard.last_error != "")
        .order_by(CompanyBoard.provider, CompanyBoard.company)
        .limit(20)
    )
    ai_fallbacks = await _count(
        session,
        select(func.count()).where(
            TailoredResume.updated_at > week_ago, TailoredResume.method == "basic"
        ),
    )
    return {
        "email_failures_24h": {k: int(v) for k, v in email.items()},
        "applications_failed_7d": [
            {"error": (e or "")[:200], "count": int(n)} for e, n in failed_apps.all()
        ],
        "harvests_7d": [
            {
                "source": r.source,
                "status": r.status,
                "at": r.started_at.isoformat(),
                "error": r.error[:200],
            }
            for r in harvests
        ],  # fmt: skip
        "broken_boards": [
            {
                "provider": b.provider,
                "token": b.token,
                "company": b.company,
                "error": b.last_error[:200],
            }
            for b in broken_boards
        ],  # fmt: skip
        "tailoring_without_ai_7d": ai_fallbacks,
    }


async def reviews(session: AsyncSession) -> dict[str, Any]:
    row = (await session.execute(
        select(func.count(), func.avg(PlatformReview.rating))
    )).one()  # fmt: skip
    tags = dict(
        (await session.execute(
            select(PlatformReview.outcome_tag, func.count())
            .where(PlatformReview.outcome_tag != "").group_by(PlatformReview.outcome_tag)
        )).all()
    )  # fmt: skip
    return {
        "count": int(row[0] or 0),
        "average": round(float(row[1]), 2) if row[1] is not None else None,
        "outcomes": {k: int(v) for k, v in tags.items()},
    }


async def recent_signups(session: AsyncSession, limit: int = 25) -> list[dict[str, Any]]:
    users = list(await session.scalars(select(User).order_by(User.created_at.desc()).limit(limit)))
    ids = [u.id for u in users]
    confirmed = set(
        await session.scalars(
            select(Profile.user_id).where(
                Profile.user_id.in_(ids), Profile.facts_confirmed_at.is_not(None)
            )
        )
    )
    applied = dict(
        (await session.execute(
            select(Application.user_id, func.count())
            .where(Application.user_id.in_(ids), Application.status.in_(SUBMITTED))
            .group_by(Application.user_id)
        )).all()
    )  # fmt: skip
    return [
        {
            "email": u.email,
            "joined": u.created_at.isoformat(),
            "last_seen": u.last_seen_at.isoformat() if u.last_seen_at else None,
            "verified": u.verified_at is not None,
            "profile_confirmed": u.id in confirmed,
            "applications": int(applied.get(u.id, 0)),
            "is_admin": u.is_admin,
        }
        for u in users
    ]


async def admins(session: AsyncSession) -> dict[str, Any]:
    rows = await session.scalars(select(User.email).where(User.is_admin.is_(True)))
    return {"current": sorted(rows), "configured": sorted(admin_emails())}


async def compute(session: AsyncSession, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    return {
        "generated_at": now.isoformat(),
        "students": await students(session, now),
        "funnel": await funnel(session),
        "help": await help_given(session),
        "outcomes": await outcomes(session),
        "jobs": await jobs(session, now),
        "failures": await failures(session, now),
        "reviews": await reviews(session),
        "recent_signups": await recent_signups(session),
        "admins": await admins(session),
    }
