import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

OTP_PATTERN = r"^\d{6}$"


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def _normalize(cls, v: str) -> str:
        return v.strip().lower()


class EmailOnly(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def _normalize(cls, v: str) -> str:
        return v.strip().lower()


class VerifyRequest(EmailOnly):
    code: str = Field(pattern=OTP_PATTERN)


class ResetRequest(VerifyRequest):
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class PasswordConfirm(BaseModel):
    password: str


class Message(BaseModel):
    message: str


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    verified: bool
    is_admin: bool
    created_at: datetime
    onboarding: dict[str, bool]
    own_llm: bool = False  # their own AI key or Ollama, not the shared key
    has_extension: bool = False  # created a browser extension token that isn't revoked
