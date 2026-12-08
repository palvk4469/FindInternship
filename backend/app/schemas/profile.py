"""The student's master profile.

`ProfileFacts` is the single source of truth for everything FindIntern may claim about the
student. Resume tailoring (M3) may only select, reorder and rephrase these facts; the guard
checks generated text against them by `id`.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Bullet(_Strict):
    id: str = ""
    text: str = Field(max_length=600)


class Experience(_Strict):
    id: str = ""
    company: str = Field(max_length=200)
    title: str = Field(max_length=200)
    location: str = ""
    start: str = ""  # free-form as written on the resume, e.g. "Jun 2025"
    end: str = ""  # "" or "Present" for ongoing
    bullets: list[Bullet] = Field(default_factory=list, max_length=20)


class Project(_Strict):
    id: str = ""
    name: str = Field(max_length=200)
    link: str = ""
    tech: list[str] = Field(default_factory=list, max_length=30)
    bullets: list[Bullet] = Field(default_factory=list, max_length=20)


class Education(_Strict):
    id: str = ""
    institution: str = Field(max_length=200)
    degree: str = ""
    field: str = ""
    start: str = ""
    end: str = ""
    grade: str = ""  # e.g. "CGPA 8.4/10"


class ProfileFacts(_Strict):
    summary: str = Field(default="", max_length=1500)
    skills: list[str] = Field(default_factory=list, max_length=150)
    experience: list[Experience] = Field(default_factory=list, max_length=30)
    projects: list[Project] = Field(default_factory=list, max_length=40)
    education: list[Education] = Field(default_factory=list, max_length=10)
    achievements: list[Bullet] = Field(default_factory=list, max_length=40)
    certifications: list[Bullet] = Field(default_factory=list, max_length=40)
    languages: list[str] = Field(default_factory=list, max_length=20)


class Links(_Strict):
    linkedin: str = ""
    github: str = ""
    portfolio: str = ""
    other: list[str] = Field(default_factory=list, max_length=10)


class Contact(_Strict):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    links: Links = Field(default_factory=Links)


class ExtractionResult(_Strict):
    contact: Contact
    facts: ProfileFacts
    suggested_roles: list[str] = Field(default_factory=list, max_length=10)


class ProfileIn(_Strict):
    full_name: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=40)
    location: str = Field(default="", max_length=200)
    links: Links = Field(default_factory=Links)
    work_authorization: str = Field(default="", max_length=200)
    availability: str = Field(default="", max_length=200)
    expected_stipend: int | None = Field(default=None, ge=0, le=10_000_000)  # ₹ per month
    current_ctc: int | None = Field(default=None, ge=0, le=2_000_000_000)  # ₹ per year
    expected_ctc: int | None = Field(default=None, ge=0, le=2_000_000_000)  # ₹ per year
    notice_period_days: int | None = Field(default=None, ge=0, le=365)


class ProfileOut(ProfileIn):
    model_config = ConfigDict(from_attributes=True)
    facts: ProfileFacts
    facts_confirmed_at: datetime | None


class FactsUpdate(_Strict):
    facts: ProfileFacts
    confirm: bool = False
