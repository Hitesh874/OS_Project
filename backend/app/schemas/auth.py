"""
AI-OS Doctor - User Authentication Pydantic Schemas
Validates registration, login, JWT token payloads, and profile responses.
"""

import re
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class UserRegisterRequest(BaseModel):
    """Payload to register a new user operator account."""
    email: str = Field(..., description="Valid operator email address")
    password: str = Field(..., min_length=6, description="Password (minimum 6 characters)")
    full_name: str = Field(..., min_length=2, max_length=100, description="Full name or team identifier")

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
        if not re.match(pattern, v.strip()):
            raise ValueError("Invalid email format.")
        return v.strip().lower()


class UserLoginRequest(BaseModel):
    """Credentials payload for JWT token issuance."""
    email: str = Field(..., description="Registered email address")
    password: str = Field(..., description="Plaintext password")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class TokenResponse(BaseModel):
    """Access token payload returned upon successful authentication."""
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    full_name: str


class UserProfileResponse(BaseModel):
    """Authenticated user profile details."""
    id: str
    email: str
    full_name: str
    created_at: str

