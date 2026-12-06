"""A student's real results: what was sent, and what got an answer.

Private to the student. Rates are only shown with enough emails behind them, and replies can only
be counted for emails FindIntern sent (and seen with reply tracking, or marked by hand).
"""

import statistics
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, CompanySignal, Outreach, UserSettings

MIN_FOR_RATE = 5  # fewer emails than this and a percentage says more about luck
WEEKS = 8


@dataclass
class Bucket:
    key: str
    label: str
    sent: int = 0
    replied: int = 0
    positive: int = 0
    rate: int | None = None  # % replied, when there are enough

    def add(self, replied: bool, positive: bool) -> None:
        self.sent += 1
        self.replied += replied
        self.positive += positive

    def finish(self) -> "Bucket":
        self.rate = round(100 * self.replied / self.sent) if self.sent >= MIN_FOR_RATE else None
        return self


@dataclass
class Outcomes:
    tracking: bool
    min_for_rate: int
    total: Bucket
    channels: list[Bucket]
    quality: list[Bucket]
    why_now: list[Bucket]
    weeks: list[dict[str, Any]] = field(default_factory=list)
    median_reply_days: float | None = None
    bounced: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _quality_band(score: int) -> str:
    return "high" if score >= 80 else "mid" if score >= 60 else "low"


async def compute(session: AsyncSession, user_id: uuid.UUID, now: datetime) -> Outcomes:
    settings = await session.get(UserSettings, user_id)
    total = Bucket("all", "Everything sent")
    channels = {
        "outreach": Bucket("outreach", "Outreach emails"),
        "email": Bucket("email", "Applications by email"),
        "form": Bucket("form", "Application forms"),
        "handoff": Bucket("handoff", "Applied on the site yourself"),
    }
    quality = {
        "high": Bucket("high", "Reply-worthiness 80–100"),
        "mid": Bucket("mid", "60–79"),
        "low": Bucket("low", "Under 60"),
    }
    why_now = {
        "funding": Bucket("funding", "Just raised money"),
        "hiring": Bucket("hiring", "Posted in a hiring thread"),
        "none": Bucket("none", "No recent news"),
    }
    start = (now - timedelta(weeks=WEEKS - 1)).date()
    start -= timedelta(days=start.weekday())  # Monday
    weeks = {start + timedelta(weeks=i): {"sent": 0, "replied": 0} for i in range(WEEKS)}
    delays: list[float] = []

    def count_week(sent_at: datetime, replied: bool) -> None:
        day = sent_at.date()
        monday = day - timedelta(days=day.weekday())
        if monday in weeks:
            weeks[monday]["sent"] += 1
            weeks[monday]["replied"] += replied

    rows = await session.execute(
        select(Outreach, CompanySignal.kind)
        .outerjoin(CompanySignal, CompanySignal.id == Outreach.signal_id)
        .where(Outreach.user_id == user_id, Outreach.sent_at.is_not(None))
    )  # fmt: skip
    bounced = 0
    for o, signal_kind in rows.all():
        if o.status == "failed":  # bounced or refused: never reached anyone
            bounced += 1
            continue
        replied, positive = o.replied_at is not None, o.reply_kind == "positive"
        for bucket in (total, channels["outreach"], quality[_quality_band(o.quality)],
                       why_now.get(signal_kind or "none", why_now["none"])):  # fmt: skip
            bucket.add(replied, positive)
        assert o.sent_at is not None
        count_week(o.sent_at, replied)
        if o.replied_at:
            delays.append((o.replied_at - o.sent_at).total_seconds() / 86_400)

    apps = await session.scalars(
        select(Application).where(
            Application.user_id == user_id, Application.submitted_at.is_not(None),
            Application.status.in_(("submitted", "replied", "withdrawn")),
        )
    )  # fmt: skip
    for a in apps:
        replied, positive = a.replied_at is not None, a.reply_kind == "positive"
        total.add(replied, positive)
        channels.get(a.channel, channels["handoff"]).add(replied, positive)
        assert a.submitted_at is not None
        count_week(a.submitted_at, replied)
        if a.replied_at:
            delays.append((a.replied_at - a.submitted_at).total_seconds() / 86_400)

    return Outcomes(
        tracking=bool(settings and settings.imap_enabled),
        min_for_rate=MIN_FOR_RATE,
        total=total.finish(),
        channels=[b.finish() for b in channels.values() if b.sent],
        quality=[b.finish() for b in quality.values() if b.sent],
        why_now=[b.finish() for b in why_now.values() if b.sent],
        weeks=[{"week": d.isoformat(), **v} for d, v in weeks.items()],
        median_reply_days=round(statistics.median(delays), 1) if delays else None,
        bounced=bounced,
    )
