from fastapi import FastAPI, Request, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from app.auth import router as auth_router
from app.routes import public_router, protected_router
from ai_routes import ai_router
from triage_routes import triage_router

# Initialize FastAPI application with custom metadata for OpenAPI / Swagger UI
app = FastAPI(
    title="FastAPI + Supabase Auth API",
    description="Production-quality REST API using FastAPI and Supabase Authentication.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)


# Exception Handler for HTTP exceptions (ensures standard JSON error responses)
@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """
    Standardize HTTP exceptions to return JSON with an 'error' field.
    """
    if isinstance(exc.detail, dict):
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": str(exc.detail)}
    )


# Exception Handler for Request Validation Errors (Pydantic / missing fields)
@app.exception_handler(RequestValidationError)
async def custom_validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """
    Stage 1 Requirement: Validate missing fields and return HTTP 400 for invalid input.
    """
    errors = exc.errors()
    error_msg = "Invalid input or missing required fields."
    if errors:
        loc = errors[0].get("loc", [])
        field_name = loc[-1] if loc else "field"
        detail_msg = errors[0].get("msg", "")
        error_msg = f"Validation error on '{field_name}': {detail_msg}"
    
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": error_msg}
    )


# Include Routers
app.include_router(auth_router)
app.include_router(public_router)
app.include_router(protected_router)
app.include_router(ai_router)
app.include_router(triage_router)



@app.get("/", include_in_schema=False)
async def root():
    """Root redirect / welcome message."""
    return {"message": "FastAPI + Supabase Auth API is running. Visit /docs for API documentation."}
