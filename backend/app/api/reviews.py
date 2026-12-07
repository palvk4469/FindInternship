"""Community reviews & helpful ratings from verified FindIntern users."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select

from app.deps import AdminUser, OptionalUser, SessionDep, VerifiedUser
from app.models import PlatformReview, Profile, ReviewHelpfulVote
from app.ratelimit import limit
from app.schemas.auth import Message
from app.schemas.reviews import ReviewHelpfulOut, ReviewIn, ReviewOut, ReviewSummaryOut

router = APIRouter(prefix="/reviews", tags=["reviews"])


def _clean_line(value: str) -> str:
    return " ".join(value.split())


def _clean_body(value: str) -> str:
    lines = [" ".join(line.split()) for line in value.strip().splitlines()]
    return "\n".join(lines).strip()


def _to_out(
    review: PlatformReview,
    *,
    viewer_id: uuid.UUID | None,
    voted_ids: set[uuid.UUID],
) -> ReviewOut:
    return ReviewOut(
        id=review.id,
        author_name=review.author_name,
        author_role=review.author_role,
        rating=review.rating,
        helpful=review.helpful,
        feature_area=review.feature_area,
        outcome_tag=review.outcome_tag,
        title=review.title,
        comment=review.comment,
        helpful_votes=review.helpful_votes,
        viewer_voted=review.id in voted_ids,
        is_mine=viewer_id is not None and review.user_id == viewer_id,
        created_at=review.created_at,
        updated_at=review.updated_at,
    )


@router.get("", dependencies=[Depends(limit("reviews_list", per_ip=(2000, 3600)))])
async def list_reviews(
    response: Response,
    session: SessionDep,
    viewer: OptionalUser,
    feature_area: Literal[
        "", "overall", "matching", "tailoring", "outreach", "applying", "prep"
    ] = "",
    rating: Annotated[int | None, Query(ge=1, le=5)] = None,
    helpful_only: bool = False,
    sort: Literal["helpful", "recent", "top"] = "helpful",
    page: Annotated[int, Query(ge=1, le=50)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 12,
) -> ReviewSummaryOut:
    # Totals over every review, computed in the database.
    by_rating = dict(
        (
            await session.execute(
                select(PlatformReview.rating, func.count()).group_by(PlatformReview.rating)
            )
        ).all()
    )
    counts: dict[int, int] = {n: int(by_rating.get(n, 0)) for n in (5, 4, 3, 2, 1)}
    total_all = sum(counts.values())
    rating_sum = sum(n * c for n, c in counts.items())
    helpful_yes = (
        await session.scalar(
            select(func.count()).select_from(PlatformReview).where(PlatformReview.helpful.is_(True))
        )
        or 0
    )
    average_rating = round(rating_sum / total_all, 1) if total_all else 0.0
    helpful_percent = round((helpful_yes / total_all) * 100) if total_all else 0

    stmt = select(PlatformReview)
    if feature_area:
        stmt = stmt.where(PlatformReview.feature_area == feature_area)
    if rating is not None:
        stmt = stmt.where(PlatformReview.rating == rating)
    if helpful_only:
        stmt = stmt.where(PlatformReview.helpful.is_(True))
    matching = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    if sort == "recent":
        stmt = stmt.order_by(PlatformReview.updated_at.desc(), PlatformReview.created_at.desc())
    elif sort == "top":
        stmt = stmt.order_by(
            PlatformReview.rating.desc(),
            PlatformReview.helpful_votes.desc(),
            PlatformReview.updated_at.desc(),
        )
    else:
        stmt = stmt.order_by(
            PlatformReview.helpful_votes.desc(),
            PlatformReview.rating.desc(),
            PlatformReview.updated_at.desc(),
        )

    rows = list(await session.scalars(stmt.offset((page - 1) * page_size).limit(page_size)))

    viewer_id = viewer.id if viewer is not None else None
    mine_row = (
        await session.scalar(select(PlatformReview).where(PlatformReview.user_id == viewer_id))
        if viewer_id is not None
        else None
    )

    voted_ids: set[uuid.UUID] = set()
    if viewer_id is not None and (rows or mine_row is not None):
        target_ids = {r.id for r in rows}
        if mine_row is not None:
            target_ids.add(mine_row.id)
        voted_ids = set(
            await session.scalars(
                select(ReviewHelpfulVote.review_id).where(
                    ReviewHelpfulVote.user_id == viewer_id,
                    ReviewHelpfulVote.review_id.in_(target_ids),
                )
            )
        )

    if viewer is None:
        response.headers["Cache-Control"] = "public, max-age=30"

    return ReviewSummaryOut(
        total=total_all,
        matching=matching,
        average_rating=average_rating,
        helpful_percent=helpful_percent,
        counts_by_rating=counts,
        mine=_to_out(mine_row, viewer_id=viewer_id, voted_ids=voted_ids) if mine_row else None,
        items=[_to_out(r, viewer_id=viewer_id, voted_ids=voted_ids) for r in rows],
        page=page,
        page_size=page_size,
    )


@router.put("/mine", dependencies=[Depends(limit("reviews_write", per_user=(15, 3600)))])
async def upsert_my_review(body: ReviewIn, user: VerifiedUser, session: SessionDep) -> ReviewOut:
    comment = _clean_body(body.comment)
    if len(comment) < 10:
        raise HTTPException(422, "Please write at least 10 characters in your review.")

    author_name = _clean_line(body.author_name)
    if not author_name:
        profile = await session.scalar(select(Profile).where(Profile.user_id == user.id))
        author_name = _clean_line(profile.full_name) if profile else ""
    if not author_name:
        raise HTTPException(422, "Please add a display name for your review.")

    author_role = _clean_line(body.author_role)
    title = _clean_line(body.title)

    review = await session.scalar(select(PlatformReview).where(PlatformReview.user_id == user.id))
    if review is None:
        review = PlatformReview(
            user_id=user.id,
            author_name=author_name,
            author_role=author_role,
            rating=body.rating,
            helpful=body.helpful,
            feature_area=body.feature_area,
            outcome_tag=body.outcome_tag,
            title=title,
            comment=comment,
        )
        session.add(review)
    else:
        review.author_name = author_name
        review.author_role = author_role
        review.rating = body.rating
        review.helpful = body.helpful
        review.feature_area = body.feature_area
        review.outcome_tag = body.outcome_tag
        review.title = title
        review.comment = comment

    await session.commit()
    await session.refresh(review)
    return _to_out(review, viewer_id=user.id, voted_ids=set())


@router.delete("/mine")
async def delete_my_review(user: VerifiedUser, session: SessionDep) -> Message:
    review = await session.scalar(select(PlatformReview).where(PlatformReview.user_id == user.id))
    if review is None:
        raise HTTPException(404, "You haven't posted a review yet.")
    await session.delete(review)
    await session.commit()
    return Message(message="Your review has been removed.")


@router.post(
    "/{review_id}/helpful",
    dependencies=[Depends(limit("reviews_vote", per_user=(60, 3600)))],
)
async def toggle_helpful(
    review_id: uuid.UUID, user: VerifiedUser, session: SessionDep
) -> ReviewHelpfulOut:
    review = await session.get(PlatformReview, review_id)
    if review is None:
        raise HTTPException(404, "Review not found.")
    if review.user_id == user.id:
        raise HTTPException(400, "You can't mark your own review helpful.")

    existing = await session.get(ReviewHelpfulVote, (review.id, user.id))
    if existing is None:
        session.add(ReviewHelpfulVote(review_id=review.id, user_id=user.id))
        viewer_voted = True
    else:
        await session.delete(existing)
        viewer_voted = False

    await session.flush()
    count = (
        await session.scalar(
            select(func.count())
            .select_from(ReviewHelpfulVote)
            .where(ReviewHelpfulVote.review_id == review.id)
        )
        or 0
    )
    review.helpful_votes = count
    await session.commit()
    return ReviewHelpfulOut(helpful_votes=count, viewer_voted=viewer_voted)


@router.delete("/{review_id}")
async def remove_review(review_id: uuid.UUID, admin: AdminUser, session: SessionDep) -> Message:
    """Moderation: an admin removes a review that breaks the rules (spam, abuse, personal data)."""
    review = await session.get(PlatformReview, review_id)
    if review is None:
        raise HTTPException(404, "Review not found.")
    await session.delete(review)
    await session.commit()
    return Message(message="Review removed.")
