"""Keep the database small and personal data minimal."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AlertLog,
    Application,
    CompanySignal,
    EmailLog,
    EmailOTP,
    HarvestRun,
    Job,
    MatchRun,
    PersonalToken,
)

CLOSED_JOBS_AFTER = timedelta(days=90)
EMAIL_LOG_AFTER = timedelta(days=180)
RUNS_AFTER = timedelta(days=60)
OTP_AFTER = timedelta(days=7)
SIGNALS_AFTER = timedelta(days=180)
ALERT_LOG_AFTER = timedelta(days=30)  # longer than alerts.WINDOW, so nothing is sent twice


async def purge(session: AsyncSession, now: datetime | None = None) -> dict[str, int]:
    now = now or datetime.now(UTC)
    has_application = exists(select(Application.id).where(Application.job_id == Job.id))
    # Links from duplicate listings are cleared by the foreign key (ON DELETE SET NULL).
    results: dict[str, int] = {}
    statements = {
        "jobs": delete(Job).where(
            Job.status.in_(("closed", "expired")),
            Job.last_seen < now - CLOSED_JOBS_AFTER,
            ~has_application,
        ),
        "email_log": delete(EmailLog).where(EmailLog.created_at < now - EMAIL_LOG_AFTER),
        "harvest_runs": delete(HarvestRun).where(HarvestRun.started_at < now - RUNS_AFTER),
        "match_runs": delete(MatchRun).where(MatchRun.started_at < now - RUNS_AFTER),
        "alert_log": delete(AlertLog).where(AlertLog.sent_at < now - ALERT_LOG_AFTER),
        "signals": delete(CompanySignal).where(CompanySignal.published_at < now - SIGNALS_AFTER),
        "email_otps": delete(EmailOTP).where(EmailOTP.created_at < now - OTP_AFTER),
        "tokens": delete(PersonalToken).where(
            and_(PersonalToken.revoked_at.is_not(None), PersonalToken.revoked_at < now - RUNS_AFTER)
        ),
    }
    for name, stmt in statements.items():
        result = await session.execute(stmt.execution_options(synchronize_session=False))
        results[name] = result.rowcount or 0  # type: ignore[attr-defined]
    await session.commit()
    return results
