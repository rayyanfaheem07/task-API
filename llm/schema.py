"""
Pydantic schemas and Enum definitions for LLM Triage feature.
"""

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, field_validator


class CategoryEnum(str, Enum):
    BILLING = "billing"
    BUG = "bug"
    FEATURE = "feature"
    OTHER = "other"


class UrgencyEnum(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class TriageRequest(BaseModel):
    """Input payload for customer support message triage."""
    text: str = Field(..., example="I was charged twice for my subscription!", description="Customer support message text (1-2000 chars)")

    @field_validator("text", mode="before")
    @classmethod
    def validate_text(cls, value: Any) -> str:
        if value is None:
            raise ValueError("text is required")
        if not isinstance(value, str):
            raise ValueError("text must be a valid string")
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("text cannot be empty or whitespace-only")
        if len(trimmed) > 2000:
            raise ValueError("text length cannot exceed 2000 characters")
        return trimmed


class TriageResponse(BaseModel):
    """Validated output structure produced by LLM classification."""
    category: CategoryEnum = Field(..., example=CategoryEnum.BILLING, description="Message category")
    urgency: UrgencyEnum = Field(..., example=UrgencyEnum.HIGH, description="Urgency level")
    confidence: float = Field(..., ge=0.0, le=1.0, example=0.96, description="Classification confidence (0.0 to 1.0)")
    reason: str = Field(..., example="The customer reports being charged twice.", description="Brief classification rationale")
