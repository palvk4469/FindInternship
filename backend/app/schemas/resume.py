import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    label: str
    filename: str
    size_bytes: int
    page_count: int
    tags: list[str]
    status: str
    error: str
    created_at: datetime
    has_extraction: bool = False
    extraction_method: str = ""


class ResumeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str | None = Field(default=None, min_length=1, max_length=100)
    tags: list[str] | None = Field(default=None, max_length=30)
