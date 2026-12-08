import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.jobs import JobOut


class ApplyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    match_id: uuid.UUID


class SendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject: str | None = Field(default=None, min_length=3, max_length=300)
    body: str | None = Field(default=None, min_length=20, max_length=10_000)
    override_cooldown: bool = False


class MarkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["applied", "skip", "withdraw", "reopen"]
    note: str = Field(default="", max_length=500)


ApplicationResult = Literal["", "interview", "offer", "accepted", "rejected"]


class ResultRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    result: ApplicationResult


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    at: datetime
    from_status: str
    to_status: str
    actor: str
    note: str


class ApplicationOut(BaseModel):
    id: uuid.UUID
    status: str
    channel: str
    auto: bool
    to_address: str
    subject: str
    body: str
    action_reason: str
    scheduled_at: datetime | None
    submitted_at: datetime | None
    replied_at: datetime | None = None
    reply_kind: str = ""
    result: str = ""
    result_at: datetime | None = None
    error: str
    created_at: datetime
    updated_at: datetime
    match_id: uuid.UUID | None
    job: JobOut
    form_url: str = ""
    form_plan: list[dict[str, object]] = []
    student_submits: bool = False
    has_screenshot: bool = False
    has_resume: bool = False
    warnings: list[str] = []


class ApplicationDetail(ApplicationOut):
    events: list[EventOut]


class ApplicationPage(BaseModel):
    items: list[ApplicationOut]
    total: int
    counts: dict[str, int]


class TokenRequest(BaseModel):
    token: str = Field(max_length=2000)


class ActionPreview(BaseModel):
    action: str
    role: str
    company: str
    status: str


class AnswersUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answers: dict[str, str] = Field(max_length=200)
    remember: bool = True


class SavedAnswerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    question: str
    answer: str
    updated_at: datetime
