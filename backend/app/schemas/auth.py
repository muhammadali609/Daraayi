import string
import uuid
from datetime import datetime
from typing import Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

_SPECIAL_CHARS = set(string.punctuation)


def _validate_password_strength(v: str) -> str:
    """Shared FR-004 / FR-005 password strength checker."""
    if len(v) < 10:
        raise ValueError("Must be at least 10 characters")
    if not any(c.isupper() for c in v):
        raise ValueError("Must contain at least one uppercase letter")
    if not any(c.islower() for c in v):
        raise ValueError("Must contain at least one lowercase letter")
    if not any(c.isdigit() for c in v):
        raise ValueError("Must contain at least one digit")
    if not any(c in _SPECIAL_CHARS for c in v):
        raise ValueError("Must contain at least one special character (!@#$ etc.)")
    return v


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return _validate_password_strength(v)


class RegisterResponse(BaseModel):
    id: uuid.UUID
    email: str
    is_email_verified: bool
    created_at: datetime
    message: str


class VerifyEmailRequest(BaseModel):
    token: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: Optional[str]
    is_email_verified: bool
    tier: str
    currency_preference: str
    timezone: str
    created_at: datetime


# ---------------------------------------------------------------------------
# FR-018 / FR-020 / FR-021 — Profile management
# ---------------------------------------------------------------------------

class UpdateProfileRequest(BaseModel):
    display_name: Optional[str] = Field(None, min_length=1, max_length=100)
    currency_preference: Optional[Literal["Rs", "PKR"]] = None
    timezone: Optional[str] = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, KeyError):
            raise ValueError(f"Invalid IANA timezone identifier: {v!r}")
        return v


# ---------------------------------------------------------------------------
# FR-019 — Password change (authenticated user)
# ---------------------------------------------------------------------------

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        return _validate_password_strength(v)


# ---------------------------------------------------------------------------
# FR-015 / FR-016 / FR-017 — Password reset (unauthenticated flow)
# ---------------------------------------------------------------------------

class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        return _validate_password_strength(v)


# ---------------------------------------------------------------------------
# FR-088 — Account self-deletion
# ---------------------------------------------------------------------------

class DeleteAccountRequest(BaseModel):
    password: str
