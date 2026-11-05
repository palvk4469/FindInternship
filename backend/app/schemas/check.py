from typing import Literal

from pydantic import BaseModel, Field

from app.services.offercheck import MAX_CHARS


class CheckRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_CHARS * 2)


class FindingOut(BaseModel):
    id: str
    level: Literal["high", "medium", "low"]
    title: str
    why: str


class CheckOut(BaseModel):
    verdict: Literal["risky", "concerns", "none", "too_short"]
    headline: str
    findings: list[FindingOut]
    next_steps: list[str]
