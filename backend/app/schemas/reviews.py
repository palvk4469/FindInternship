import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FeatureArea = Literal["overall", "matching", "tailoring", "outreach", "applying", "prep"]
OutcomeTag = Literal[
    "",
    "Got replies",
    "Landed interview",
    "Landed offer",
    "Saved hours",
    "Still looking",
]


class ReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    author_name: str = Field(default="", max_length=80)
    author_role: str = Field(default="", max_length=100)
    rating: int = Field(ge=1, le=5)
    helpful: bool = True
    feature_area: FeatureArea = "overall"
    outcome_tag: OutcomeTag = ""
    title: str = Field(default="", max_length=120)
    comment: str = Field(min_length=10, max_length=1000)


class ReviewOut(BaseModel):
    id: uuid.UUID
    author_name: str
    author_role: str
    rating: int
    helpful: bool
    feature_area: str
    outcome_tag: str
    title: str
    comment: str
    helpful_votes: int
    viewer_voted: bool
    is_mine: bool
    created_at: datetime
    updated_at: datetime


class ReviewSummaryOut(BaseModel):
    total: int  # every review
    matching: int  # reviews that pass the filters, for paging
    average_rating: float
    helpful_percent: int
    counts_by_rating: dict[int, int]
    mine: ReviewOut | None
    items: list[ReviewOut]
    page: int
    page_size: int


class ReviewHelpfulOut(BaseModel):
    helpful_votes: int
    viewer_voted: bool
