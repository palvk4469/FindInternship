import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SupportKind = Literal["github_star", "shared", "contributed", "tip"]
SupportChannel = Literal["", "github_sponsors", "razorpay", "buymeacoffee", "stripe"]
SupportPurpose = Literal["", "general", "hosting", "ai_credits", "domain"]
SupportMilestone = Literal[
    "",
    "Landed internship",
    "Landed full-time job",
    "Got interviews",
    "Saved hours",
]


class SupportChannelsOut(BaseModel):
    github_sponsors_url: str
    razorpay_url: str
    buymeacoffee_url: str
    stripe_url: str
    message: str


class SupportCountsOut(BaseModel):
    total_supporters: int
    stars_logged: int
    shares_logged: int
    tips_logged: int


class SupportActionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    supporter_name: str = Field(default="", max_length=80)
    kind: SupportKind
    channel: SupportChannel = ""
    purpose: SupportPurpose = "general"
    amount_inr: int | None = Field(default=None, ge=1, le=500_000)
    milestone: SupportMilestone = ""
    note: str = Field(default="", max_length=280)
    is_public: bool = True


class SupportActionOut(BaseModel):
    id: uuid.UUID
    supporter_name: str
    kind: str
    channel: str
    purpose: str
    amount_inr: int | None
    milestone: str
    note: str
    is_mine: bool
    created_at: datetime


class SupportSummaryOut(BaseModel):
    channels: SupportChannelsOut
    counts: SupportCountsOut
    my_kinds: list[str]
    wall: list[SupportActionOut]
