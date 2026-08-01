from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional, Any


class SignUpRequest(BaseModel):
    """Request model for user signup."""
    email: str
    password: str

    @field_validator("email", "password")
    @classmethod
    def validate_not_empty(cls, value: str, info) -> str:
        """Ensure fields are not empty or only whitespace."""
        if not value or not value.strip():
            raise ValueError(f"{info.field_name} must not be empty.")
        return value.strip()


class LoginRequest(BaseModel):
    """Request model for user login."""
    email: str
    password: str

    @field_validator("email", "password")
    @classmethod
    def validate_not_empty(cls, value: str, info) -> str:
        """Ensure fields are not empty or only whitespace."""
        if not value or not value.strip():
            raise ValueError(f"{info.field_name} must not be empty.")
        return value.strip()


class TokenResponse(BaseModel):
    """Response model for successful login authentication."""
    access_token: str
    refresh_token: str


class UserProfileResponse(BaseModel):
    """Response model representing authenticated user profile."""
    id: str
    email: Optional[str] = None
    created_at: Optional[str] = None


class MessageResponse(BaseModel):
    """Generic message response model."""
    message: str


class ErrorResponse(BaseModel):
    """Standard error response model."""
    error: str
