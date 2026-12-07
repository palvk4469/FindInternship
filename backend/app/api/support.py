"""Voluntary, no-paywall support options (UPI, sponsors, GitHub stars, shares, notes)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import ColumnElement, distinct, func, or_, select

from app.config import get_settings
from app.deps import OptionalUser, SessionDep, VerifiedUser
from app.models import SupportAction
from app.ratelimit import limit
from app.schemas.auth import Message
from app.schemas.support import (
    SupportActionIn,
    SupportActionOut,
    SupportChannelsOut,
    SupportCountsOut,
    SupportSummaryOut,
)
from app.sources.normalize import safe_url

router = APIRouter(prefix="/support", tags=["support"])


def _clean_line(value: str) -> str:
    return " ".join(value.split())


def _safe_link(url: str) -> str:
    cleaned = url.strip()
    return cleaned if cleaned and safe_url(cleaned) else ""


def _channels() -> SupportChannelsOut:
    cfg = get_settings()
    return SupportChannelsOut(
        github_sponsors_url=_safe_link(cfg.support_github_sponsors_url),
        razorpay_url=_safe_link(cfg.support_razorpay_url),
        buymeacoffee_url=_safe_link(cfg.support_buymeacoffee_url),
        stripe_url=_safe_link(cfg.support_stripe_url),
        message=_clean_line(cfg.support_message),
    )


WALL_SIZE = 18


def _to_out(row: SupportAction, *, viewer_id: uuid.UUID | None) -> SupportActionOut:
    mine = viewer_id is not None and row.user_id == viewer_id
    return SupportActionOut(
        id=row.id,
        supporter_name=row.supporter_name,
        kind=row.kind,
        channel=row.channel,
        purpose=row.purpose,
        # Tips are self-reported and unverified: only the student who logged one sees the amount.
        amount_inr=row.amount_inr if mine else None,
        milestone=row.milestone,
        note=row.note,
        is_mine=mine,
        created_at=row.created_at,
    )


@router.get("", dependencies=[Depends(limit("support_get", per_ip=(2000, 3600)))])
async def support_summary(
    response: Response, session: SessionDep, viewer: OptionalUser
) -> SupportSummaryOut:
    counted = await session.execute(
        select(SupportAction.kind, func.count()).group_by(SupportAction.kind)
    )
    by_kind: dict[str, int] = {kind: n for kind, n in counted}
    supporters = await session.scalar(select(func.count(distinct(SupportAction.user_id)))) or 0
    viewer_id = viewer.id if viewer is not None else None
    visible: ColumnElement[bool] = SupportAction.is_public.is_(True)
    if viewer_id is not None:
        visible = or_(visible, SupportAction.user_id == viewer_id)
    rows = await session.scalars(
        select(SupportAction).where(visible)
        .order_by(SupportAction.created_at.desc()).limit(WALL_SIZE)
    )  # fmt: skip
    wall = [_to_out(r, viewer_id=viewer_id) for r in rows]
    my_kinds: list[str] = []
    if viewer_id is not None:
        my_kinds = sorted(await session.scalars(
            select(SupportAction.kind).where(SupportAction.user_id == viewer_id).distinct()
        ))  # fmt: skip

    if viewer is None:
        response.headers["Cache-Control"] = "public, max-age=30"

    return SupportSummaryOut(
        channels=_channels(),
        counts=SupportCountsOut(
            total_supporters=supporters,
            stars_logged=by_kind.get("github_star", 0),
            shares_logged=by_kind.get("shared", 0),
            tips_logged=by_kind.get("tip", 0),
        ),
        my_kinds=my_kinds,
        wall=wall,
    )


@router.post(
    "", status_code=201, dependencies=[Depends(limit("support_post", per_user=(15, 3600)))]
)
async def log_support(
    body: SupportActionIn, user: VerifiedUser, session: SessionDep
) -> SupportActionOut:
    # The wall is public: a name appears only when the student typed one.
    name = _clean_line(body.supporter_name) or "A student"

    note = _clean_line(body.note)
    amount = body.amount_inr if body.kind == "tip" else None
    channel = body.channel if body.kind == "tip" else ""
    purpose = (body.purpose or "general") if body.kind == "tip" else "general"

    row: SupportAction | None = None
    if body.kind != "tip":
        row = await session.scalar(
            select(SupportAction).where(
                SupportAction.user_id == user.id, SupportAction.kind == body.kind
            )
        )

    if row is None:
        row = SupportAction(
            user_id=user.id,
            supporter_name=name,
            kind=body.kind,
            channel=channel,
            purpose=purpose,
            amount_inr=amount,
            milestone=body.milestone,
            note=note,
            is_public=body.is_public,
        )
        session.add(row)
    else:
        row.supporter_name = name
        row.milestone = body.milestone or row.milestone
        if note:
            row.note = note
        row.is_public = body.is_public

    await session.commit()
    await session.refresh(row)
    return _to_out(row, viewer_id=user.id)


@router.delete("/{action_id}")
async def delete_support(action_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> Message:
    row = await session.scalar(
        select(SupportAction).where(SupportAction.id == action_id, SupportAction.user_id == user.id)
    )
    if row is None:
        raise HTTPException(404, "Support entry not found.")
    await session.delete(row)
    await session.commit()
    return Message(message="Removed.")
