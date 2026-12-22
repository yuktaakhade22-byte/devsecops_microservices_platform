"""Public auth contracts. Password hashes are never part of a response model."""

import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

_UPPER = re.compile(r"[A-Z]")
_LOWER = re.compile(r"[a-z]")
_DIGIT = re.compile(r"\d")
_SYMBOL = re.compile(r"[^A-Za-z0-9]")

PASSWORD_POLICY = (
    "Password must be 12 to 72 bytes and include an uppercase letter, "
    "a lowercase letter, a digit, and a symbol, with no whitespace"
)


def normalize_email(value: str) -> str:
    return value.strip().lower()


def validate_new_password(value: str) -> str:
    if any(character.isspace() for character in value):
        raise ValueError(PASSWORD_POLICY)
    if len(value.encode("utf-8")) > 72 or len(value) < 12:
        raise ValueError(PASSWORD_POLICY)
    if not (_UPPER.search(value) and _LOWER.search(value) and _DIGIT.search(value) and _SYMBOL.search(value)):
        raise ValueError(PASSWORD_POLICY)
    return value


class RegisterRequest(BaseModel):
    email: EmailStr = Field(max_length=254)
    password: str

    @field_validator("email")
    @classmethod
    def normalize(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("password")
    @classmethod
    def password_policy(cls, value: str) -> str:
        return validate_new_password(value)


class LoginRequest(BaseModel):
    email: EmailStr = Field(max_length=254)
    password: str

    @field_validator("email")
    @classmethod
    def normalize(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("password")
    @classmethod
    def password_present(cls, value: str) -> str:
        if not value or len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be between 1 and 72 bytes")
        return value


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    is_active: bool
    created_at: datetime
    updated_at: datetime
