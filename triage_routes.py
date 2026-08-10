"""
FastAPI Router for LLM Customer Support Triage endpoint.
Defines POST /triage endpoint with request/response schemas and exception mapping.
"""

from fastapi import APIRouter, status, HTTPException
from fastapi.responses import JSONResponse

from llm.schema import TriageRequest, TriageResponse
from llm.service import run_triage

triage_router = APIRouter(tags=["Triage"])


@triage_router.post(
    "/triage",
    status_code=status.HTTP_200_OK,
    response_model=TriageResponse,
    summary="Classify customer support message (AI Triage)",
    description=(
        "Takes a customer support message and asks an LLM (Groq) to classify it into category, urgency, "
        "confidence, and reason. Output is strictly validated using Pydantic. Malformed outputs trigger a "
        "repair attempt before quarantining."
    ),
    responses={
        200: {
            "model": TriageResponse,
            "description": "Successfully classified customer support message."
        },
        400: {
            "description": "Invalid input payload (empty, whitespace-only, non-string, or > 2000 characters)."
        },
        422: {
            "description": "Unprocessable LLM response (remains invalid after repair attempt)."
        },
        504: {
            "description": "LLM request gateway timeout (exceeded 30-second timeout)."
        }
    }
)
async def triage_message(payload: TriageRequest) -> TriageResponse:
    """
    1. Validates input text schema (handled automatically via Pydantic TriageRequest).
    2. Invokes run_triage service.
    3. Returns validated TriageResponse or raises appropriate HTTP exception.
    """
    return run_triage(payload.text)
