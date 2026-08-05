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


# ==============================================================================
# AI BACKGROUND JOB SCHEMAS (A6)
# ==============================================================================

class JobCreate(BaseModel):
    """Schema for submitting a new AI generation job."""
    prompt: str

    @field_validator("prompt", mode="before")
    @classmethod
    def validate_prompt(cls, value: Any) -> str:
        if value is None:
            raise ValueError("Prompt is required")
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Prompt must be a non-empty string")
        return value.strip()


class JobSubmitResponse(BaseModel):
    """Response model returned when an AI job is accepted (HTTP 202 Accepted)."""
    job_id: str
    status: str
    message: str


class JobStatusResponse(BaseModel):
    """Response model for retrieving background job details (GET /jobs/{job_id})."""
    job_id: str
    status: str
    result: Optional[str] = None
    error: Optional[str] = None
    retries: int = 0
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

