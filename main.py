"""
Task Management CRUD API
Build a complete REST API that manages a to-do list using FastAPI and in-memory storage.

This module provides all required CRUD operations, request validations, custom error handlers,
and bonus functionality (statistics, query filters, reset endpoint) in a structured manner.
"""

from fastapi import FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator
from typing import List, Dict, Any, Optional

# ==============================================================================
# FASTAPI APP INITIALIZATION
# ==============================================================================

app = FastAPI(
    title="Task API",
    description=(
        "A lightweight, professional Task Management REST API built with FastAPI "
        "using in-memory list storage. Great for learning basic CRUD concepts."
    ),
    version="1.0"
)

# ==============================================================================
# IN-MEMORY DATABASE & CONFIGURATION
# ==============================================================================

# Default starting list of tasks
DEFAULT_TASKS = [
    {
        "id": 1,
        "title": "Learn FastAPI",
        "done": False
    }
]

# State variables for holding tasks and generating autoincrement IDs
tasks: List[Dict[str, Any]] = list(DEFAULT_TASKS)
task_id_counter: int = 1


# ==============================================================================
# PYDANTIC SCHEMAS / MODELS
# ==============================================================================

class Task(BaseModel):
    """
    Representation of a Task resource in responses.
    """
    id: int
    title: str
    done: bool


class TaskCreate(BaseModel):
    """
    Schema for creating a new Task.
    """
    title: str

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: Any) -> str:
        """
        Validates the task title.
        Ensures it is a string, not empty, and does not consist purely of whitespace.
        """
        if value is None:
            raise ValueError("Title is required")
        if not isinstance(value, str):
            raise ValueError("Title must be a valid string")
        if not value.strip():
            raise ValueError("Title is required")
        return value


class TaskUpdate(BaseModel):
    """
    Schema for updating an existing Task's details.
    """
    title: Optional[str] = None
    done: Optional[bool] = None

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: Any) -> Optional[str]:
        """
        Validates the updated title if provided.
        """
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Title must be a valid string")
        if not value.strip():
            raise ValueError("Title is required")
        return value

    @field_validator("done", mode="before")
    @classmethod
    def validate_done(cls, value: Any) -> Optional[bool]:
        """
        Validates the 'done' flag to ensure it is boolean.
        """
        if value is None:
            return None
        if not isinstance(value, bool):
            raise ValueError("Done must be a boolean value")
        return value


# ==============================================================================
# CUSTOM ERROR / VALIDATION HANDLER
# ==============================================================================

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """
    Custom exception handler to catch validation errors and map them to HTTP 400 Bad Request
    with a neat, user-friendly JSON structure: {"error": "<message>"}.
    """
    errors = exc.errors()
    if not errors:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Invalid input data"}
        )

    # Inspect the first validation error to return a clear, localized message
    error = errors[0]
    loc = error.get("loc", [])
    msg = error.get("msg", "")
    err_type = error.get("type", "")

    # Target specific fields for custom error mapping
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

    if "id" in loc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Invalid task ID format"}
        )

    # General cleanup fallback
    clean_msg = msg.replace("Value error, ", "").replace("Assertion failed, ", "")
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": clean_msg}
    )


# ==============================================================================
# API ENDPOINTS
# ==============================================================================

@app.get(
    "/",
    summary="Get API Info",
    description="Returns metadata about this task API, including version and available entry points."
)
async def get_root() -> Dict[str, Any]:
    """
    Root endpoint offering a simple entrypoint summary for API consumers.
    """
    return {
        "name": "Task API",
        "version": "1.0",
        "endpoints": [
            "/tasks"
        ]
    }


@app.get(
    "/health",
    summary="Health Check",
    description="Used for system health check status monitoring. Returns okay if the server is healthy."
)
async def get_health() -> Dict[str, str]:
    """
    Simple status check route to ensure server availability.
    """
    return {
        "status": "ok"
    }


@app.get(
    "/tasks",
    response_model=List[Task],
    summary="Get Tasks list",
    description=(
        "Retrieves a list of all active tasks. "
        "Allows optional filtering by done state and text searching in titles."
    )
)
async def get_tasks(
    done: Optional[bool] = None,
    search: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Fetch all tasks, optionally filtering them by completion status or search term.
    """
    filtered_tasks = tasks

    # Filter tasks by completion status if request parameter 'done' is given
    if done is not None:
        filtered_tasks = [t for t in filtered_tasks if t["done"] == done]

    # Filter tasks by keyword search in the title (case-insensitive)
    if search is not None:
        search_query = search.strip().lower()
        filtered_tasks = [t for t in filtered_tasks if search_query in t["title"].lower()]

    return filtered_tasks


@app.get(
    "/tasks/{id}",
    response_model=Task,
    summary="Get single task",
    description="Retrieves details of a specific task by its unique ID. Returns 404 if not found."
)
async def get_task(id: int) -> Any:
    """
    Retrieve one specific task by its unique integer identifier.
    """
    # Reject non-positive IDs
    if id <= 0:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Task ID must be a positive integer"}
        )

    for task in tasks:
        if task["id"] == id:
            return task

    # Task with the given ID wasn't found
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"error": "Task not found"}
    )


@app.post(
    "/tasks",
    response_model=Task,
    status_code=status.HTTP_201_CREATED,
    summary="Create a task",
    description=(
        "Saves a new task. Generates the next available unique ID "
        "and sets completion status ('done') to False by default."
    )
)
async def create_task(task_in: TaskCreate) -> Dict[str, Any]:
    """
    Creates and stores a new task.
    """
    global task_id_counter
    task_id_counter += 1

    new_task = {
        "id": task_id_counter,
        "title": task_in.title,
        "done": False
    }
    tasks.append(new_task)
    return new_task


@app.put(
    "/tasks/{id}",
    response_model=Task,
    summary="Update task details",
    description=(
        "Updates title and/or done status of an existing task. "
        "Returns 404 for unknown IDs, and 400 for empty requests/validation issues."
    )
)
async def update_task(id: int, task_update: TaskUpdate) -> Any:
    """
    Updates specific attributes (title, done) of a target task.
    """
    # Reject non-positive IDs
    if id <= 0:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Task ID must be a positive integer"}
        )

    # Ensure the user has passed at least one updated field
    if task_update.title is None and task_update.done is None:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "At least one of 'title' or 'done' must be updated"}
        )

    for task in tasks:
        if task["id"] == id:
            # Apply patches selectively
            if task_update.title is not None:
                task["title"] = task_update.title
            if task_update.done is not None:
                task["done"] = task_update.done
            return task

    # Task was not found in database
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"error": "Task not found"}
    )


@app.delete(
    "/tasks/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete task",
    description="Deletes a task by its ID. Returns 204 No Content upon success, 404 if not found."
)
async def delete_task(id: int) -> Response:
    """
    Removes a task from in-memory database storage.
    """
    # Reject non-positive IDs
    if id <= 0:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Task ID must be a positive integer"}
        )

    global tasks
    for index, task in enumerate(tasks):
        if task["id"] == id:
            tasks.pop(index)
            # Response 204 must return empty body
            return Response(status_code=status.HTTP_204_NO_CONTENT)

    # If the task does not exist
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"error": "Task not found"}
    )


# ==============================================================================
# BONUS / OPTIONAL ENDPOINTS
# ==============================================================================

@app.get(
    "/stats",
    summary="Get database stats",
    description="Retrieves overview stats, including total number of tasks, completed count, and open count."
)
async def get_stats() -> Dict[str, int]:
    """
    Calculate simple metrics on the current in-memory task list.
    """
    total = len(tasks)
    done_count = sum(1 for t in tasks if t["done"])
    open_count = total - done_count

    return {
        "total": total,
        "done": done_count,
        "open": open_count
    }


@app.post(
    "/reset",
    summary="Reset database to defaults",
    description="Clears all dynamic tasks and resets tasks list to default static startup state."
)
async def reset_tasks() -> Dict[str, str]:
    """
    Cleans database and repopulates the standard starting values.
    """
    global tasks, task_id_counter
    tasks = list(DEFAULT_TASKS)
    task_id_counter = 1
    return {"message": "Tasks reset to default state"}
