import string
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

_SPECIAL_CHARS = set(string.punctuation)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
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
