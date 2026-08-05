"""
AI & Background Jobs Router (A6)
Defines endpoints for submitting async AI generation jobs and querying job execution status.
"""

import uuid
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, status, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from repository import get_job_repository, JobRepository

# Router for AI generation and job status
ai_router = APIRouter(tags=["AI Background Jobs"])


class JobCreate(BaseModel):
    """Schema for submitting an AI generation request."""
    prompt: str = Field(..., example="Explain FastAPI background tasks in simple terms.", description="Prompt input for AI completion")

    @field_validator("prompt", mode="before")
    @classmethod
    def validate_prompt(cls, value: Any) -> str:
        """Ensures prompt is a non-empty string."""
        if value is None:
            raise ValueError("Prompt is required")
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Prompt must be a valid non-empty string")
        return value.strip()


class JobSubmitResponse(BaseModel):
    """Response returned upon successful job creation (HTTP 202 Accepted)."""
    job_id: str = Field(..., example="3fa85f64-5717-4562-b3fc-2c963f66afa6")
    status: str = Field(..., example="pending")
    message: str = Field(..., example="Job submitted successfully")


class JobStatusResponse(BaseModel):
    """Response schema for GET /jobs/{job_id}."""
    job_id: str = Field(..., example="3fa85f64-5717-4562-b3fc-2c963f66afa6")
    status: str = Field(..., example="completed", description="Job state: pending | processing | completed | failed")
    result: Optional[str] = Field(None, example="AI generated answer text...")
    report_path: Optional[str] = Field(None, example="reports/report_3fa85f64-5717-4562-b3fc-2c963f66afa6.pdf")
    error: Optional[str] = Field(None, example=None)
    retries: int = Field(0, example=0)
    created_at: Optional[str] = Field(None, example="2026-08-05T14:40:00+00:00")
    updated_at: Optional[str] = Field(None, example="2026-08-05T14:40:01+00:00")


class ReportSubmitResponse(BaseModel):
    """Response returned upon successful report generation job creation (HTTP 202 Accepted)."""
    job_id: str = Field(..., example="3fa85f64-5717-4562-b3fc-2c963f66afa6")
    status: str = Field(..., example="pending")


@ai_router.post(
    "/ai/generate",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=JobSubmitResponse,
    summary="Submit AI Generation Job (A6)",
    description="Submits a prompt for asynchronous AI generation. Immediately returns HTTP 202 Accepted with a unique job_id."
)
@ai_router.post(
    "/generate",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=JobSubmitResponse,
    include_in_schema=False
)
async def submit_ai_job(
    payload: JobCreate,
    job_repo: JobRepository = Depends(get_job_repository)
) -> JSONResponse:
    """
    1. Generates unique UUID for job.
    2. Saves job record in database with status='pending', retries=0.
    3. Immediately returns HTTP 202 Accepted with job_id.
    """
    job_id = str(uuid.uuid4())
    job_record = job_repo.create_job(prompt=payload.prompt, job_id=job_id)
    
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={
            "job_id": job_record["job_id"],
            "status": job_record["status"],
            "message": "Job submitted successfully and is processing in the background."
        }
    )


@ai_router.post(
    "/reports/generate",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=ReportSubmitResponse,
    summary="Generate PDF Task Report Job (A8)",
    description="Submits an asynchronous job to generate a PDF summary report from tasks.db. Immediately returns HTTP 202 Accepted."
)
async def generate_report_job(
    job_repo: JobRepository = Depends(get_job_repository)
) -> JSONResponse:
    """
    1. Creates a background report generation job with prompt='REPORT_GENERATION'.
    2. Immediately returns HTTP 202 Accepted with job_id and status='pending'.
    """
    job_id = str(uuid.uuid4())
    job_record = job_repo.create_job(prompt="REPORT_GENERATION", job_id=job_id)
    
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={
            "job_id": job_record["job_id"],
            "status": job_record["status"]
        }
    )


@ai_router.get(
    "/jobs/{job_id}",
    response_model=JobStatusResponse,
    summary="Get Background Job Status",
    description="Retrieves the status, result, report_path, error, and retry details of a background job by job_id."
)
async def get_job_status(
    job_id: str,
    job_repo: JobRepository = Depends(get_job_repository)
) -> Any:
    """
    Queries database for job details by job_id.
    Returns HTTP 200 with job details or HTTP 404 if not found.
    For completed report generation jobs, includes 'report_path'.
    """
    job = job_repo.get_job(job_id)
    if not job:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Job not found"}
        )
    
    response_content = {
        "job_id": job["job_id"],
        "status": job["status"],
        "result": job.get("result"),
        "error": job.get("error"),
        "retries": job.get("retries", 0),
        "created_at": job.get("created_at"),
        "updated_at": job.get("updated_at")
    }

    if job.get("prompt") == "REPORT_GENERATION" and job.get("status") == "completed":
        response_content["report_path"] = job.get("result")

    return response_content
