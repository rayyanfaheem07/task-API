"""
Task Management REST API
FastAPI service configured with abstract TaskRepository persistence (PostgreSQL / In-Memory).

Provides full interactive Swagger UI documentation at root `/` for testing GET, POST, PUT, DELETE operations.
"""

import os
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, Request, Response, status, Depends
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
import redis

from repository import TaskRepository, get_repository
from ai_routes import ai_router
from triage_routes import triage_router
from app.auth import router as auth_router
from app.routes import public_router, protected_router

# ==============================================================================
# OPENAPI TAGS & METADATA
# ==============================================================================

tags_metadata = [
    {
        "name": "Tasks",
        "description": "Complete CRUD operations for managing task items (Create, Read, Update, Delete).",
    },
    {
        "name": "AI Background Jobs",
        "description": "Async AI prompt submission (202 Accepted) and job execution status tracking (A6).",
    },
    {
        "name": "Triage",
        "description": "LLM-powered customer support message classification with Pydantic validation.",
    },
    {
        "name": "Public Routes",
        "description": "Publicly accessible endpoints.",
    },
    {
        "name": "Protected Routes",
        "description": "Protected endpoints requiring Supabase authentication.",
    },
    {
        "name": "System & Analytics",
        "description": "System health checks, Redis cache ping, database statistics, and reset actions.",
    },
]

app = FastAPI(
    title="Task Management API",
    description="""
# 🚀 Task Management REST API

Welcome to the official interactive **Swagger UI** for the Task Management API!

Built with **FastAPI**, **PostgreSQL**, **Redis**, and **Docker Compose**. Storage is completely decoupled behind an abstract `TaskRepository` interface.

### 🌟 Key Capabilities:
- 📋 **CRUD Operations**: Test `GET`, `POST`, `PUT`, and `DELETE` endpoints directly below.
- 💾 **PostgreSQL Persistence**: Data survives container restarts via named volumes.
- ⚡ **Redis Integration**: Ping the active Redis cache using `/redis-ping`.
- 📊 **Real-time Analytics**: Query database statistics using `/stats`.

---
*Click any endpoint below and press **"Try it out"** to test live API requests!*
""",
    version="1.0.0",
    openapi_tags=tags_metadata,
    docs_url="/",
    redoc_url="/redoc"
)

# Include Routers
app.include_router(auth_router)
app.include_router(public_router)
app.include_router(protected_router)
app.include_router(ai_router)
app.include_router(triage_router)




# ==============================================================================
# PYDANTIC SCHEMAS / MODELS
# ==============================================================================

class Task(BaseModel):
    """
    Representation of a Task resource in API responses.
    """
    id: int = Field(..., example=1, description="Unique task identifier")
    title: str = Field(..., example="Learn FastAPI & Docker", description="Task title description")
    done: bool = Field(..., example=False, description="Completion status flag")


class TaskCreate(BaseModel):
    """
    Schema for creating a new Task item.
    """
    title: str = Field(..., example="Buy Milk & Groceries", description="Task title (required, non-empty)")

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: Any) -> str:
        """
        Validates task title to ensure string type and non-empty content.
        """
        if value is None:
            raise ValueError("Title is required")
        if not isinstance(value, str):
            raise ValueError("Title must be a valid string")
        if not value.strip():
            raise ValueError("Title is required")
        return value.strip()


class TaskUpdate(BaseModel):
    """
    Schema for updating an existing Task's attributes.
    """
    title: Optional[str] = Field(None, example="Updated Task Title", description="Optional new title")
    done: Optional[bool] = Field(None, example=True, description="Optional completion status boolean")

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: Any) -> Optional[str]:
        """
        Validates updated title if provided.
        """
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Title must be a valid string")
        if not value.strip():
            raise ValueError("Title is required")
        return value.strip()

    @field_validator("done", mode="before")
    @classmethod
    def validate_done(cls, value: Any) -> Optional[bool]:
        """
        Validates done flag to ensure boolean type.
        """
        if value is None:
            return None
        if not isinstance(value, bool):
            raise ValueError("Done must be a boolean value")
        return value


# ==============================================================================
# CUSTOM ERROR HANDLER
# ==============================================================================

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """
    Custom exception handler mapping validation errors to structured 400 Bad Request JSON payloads.
    Format: {"error": "<message>"}
    """
    errors = exc.errors()
    if not errors:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Invalid input data"}
        )

    error = errors[0]
    loc = error.get("loc", [])
    msg = error.get("msg", "")
    err_type = error.get("type", "")

    if "title" in loc:
        if err_type == "missing" or "Title is required" in msg:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": "Title is required"}
            )
        if "Title must be a valid string" in msg or "type" in err_type or "string" in err_type:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": "Title must be a valid string"}
            )

    if "done" in loc:
        if "Done must be a boolean value" in msg or "type" in err_type or "bool" in err_type:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": "Done must be a boolean value"}
            )

    if "prompt" in loc:
        if err_type == "missing" or "Prompt is required" in msg:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": "Prompt is required"}
            )
        if "Prompt must be" in msg or "type" in err_type or "string" in err_type:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": "Prompt must be a valid non-empty string"}
            )

    if "id" in loc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Invalid task ID format"}
        )

    clean_msg = msg.replace("Value error, ", "").replace("Assertion failed, ", "")
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": clean_msg}
    )


# ==============================================================================
# TASK ENDPOINTS (CRUD)
# ==============================================================================

@app.get(
    "/tasks",
    response_model=List[Task],
    tags=["Tasks"],
    summary="Get all tasks",
    description="Retrieves a list of all active tasks. Supports optional filtering by `done` state and text `search` in titles."
)
async def get_tasks(
    done: Optional[bool] = None,
    search: Optional[str] = None,
    repo: TaskRepository = Depends(get_repository)
) -> List[Dict[str, Any]]:
    """
    Fetch tasks with optional status and search filters.
    """
    return repo.get_all(done=done, search=search)


@app.get(
    "/tasks/{id}",
    response_model=Task,
    tags=["Tasks"],
    summary="Get single task by ID",
    description="Retrieves details of a specific task by its ID. Returns 404 if not found."
)
async def get_task(
    id: int,
    repo: TaskRepository = Depends(get_repository)
) -> Any:
    """
    Retrieve task by ID.
    """
    if id <= 0:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Task ID must be a positive integer"}
        )

    task = repo.get_by_id(id)
    if task:
        return task

    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"error": "Task not found"}
    )


@app.post(
    "/tasks",
    response_model=Task,
    status_code=status.HTTP_201_CREATED,
    tags=["Tasks"],
    summary="Create a new task",
    description="Creates a new task with given title. Generates auto-incrementing ID and defaults `done` to False."
)
async def create_task(
    task_in: TaskCreate,
    repo: TaskRepository = Depends(get_repository)
) -> Dict[str, Any]:
    """
    Create a new task.
    """
    return repo.create(task_in.title)


@app.put(
    "/tasks/{id}",
    response_model=Task,
    tags=["Tasks"],
    summary="Update task details",
    description="Updates title and/or done status of an existing task. Returns 404 if not found, 400 for empty update payload."
)
async def update_task(
    id: int,
    task_update: TaskUpdate,
    repo: TaskRepository = Depends(get_repository)
) -> Any:
    """
    Update task details by ID.
    """
    if id <= 0:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Task ID must be a positive integer"}
        )

    if task_update.title is None and task_update.done is None:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "At least one of 'title' or 'done' must be updated"}
        )

    updated_task = repo.update(id, title=task_update.title, done=task_update.done)
    if not updated_task:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Task not found"}
        )

    return updated_task


@app.delete(
    "/tasks/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Tasks"],
    summary="Delete task by ID",
    description="Deletes a task by ID. Returns 204 No Content on success, 404 if task does not exist."
)
async def delete_task(
    id: int,
    repo: TaskRepository = Depends(get_repository)
) -> Response:
    """
    Delete task by ID.
    """
    if id <= 0:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Task ID must be a positive integer"}
        )

    deleted = repo.delete(id)
    if not deleted:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Task not found"}
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ==============================================================================
# SYSTEM & ANALYTICS ENDPOINTS
# ==============================================================================

@app.get(
    "/health",
    tags=["System & Analytics"],
    summary="System Health Check",
    description="Returns server status 'ok' if application is healthy."
)
async def get_health() -> Dict[str, str]:
    """
    Health check status endpoint.
    """
    return {"status": "ok"}


@app.get(
    "/redis-ping",
    tags=["System & Analytics"],
    summary="Redis Cache Ping",
    description="Pings the Redis cache server to verify connection health."
)
async def ping_redis() -> Dict[str, Any]:
    """
    Ping Redis cache server.
    """
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    try:
        r = redis.Redis.from_url(redis_url, socket_timeout=2)
        pong = r.ping()
        return {"status": "ok", "redis_ping": pong}
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "error", "message": f"Redis connection failed: {str(e)}"}
        )


@app.get(
    "/stats",
    tags=["System & Analytics"],
    summary="Get Task Analytics Stats",
    description="Returns aggregate count statistics: total tasks, completed count, and open count."
)
async def get_stats(
    repo: TaskRepository = Depends(get_repository)
) -> Dict[str, int]:
    """
    Calculate summary statistics.
    """
    return repo.get_stats()


@app.post(
    "/reset",
    tags=["System & Analytics"],
    summary="Reset database to default tasks",
    description="Clears all task items and repopulates initial default task data."
)
async def reset_tasks(
    repo: TaskRepository = Depends(get_repository)
) -> Dict[str, str]:
    """
    Reset task dataset to default state.
    """
    repo.reset()
    return {"message": "Tasks reset to default state"}
