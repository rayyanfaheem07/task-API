"""
Task Management CRUD API
Build a complete REST API that manages a to-do list using FastAPI and SQLite database storage.

This module provides all required CRUD operations, request validations, custom error handlers,
and bonus functionality (statistics, query filters, reset endpoint) backed by SQLite database persistence.
"""

import os
import sqlite3
from contextlib import contextmanager
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator

# ==============================================================================
# FASTAPI APP INITIALIZATION
# ==============================================================================

app = FastAPI(
    title="Task API",
    description=(
        "A lightweight, professional Task Management REST API built with FastAPI "
        "backed by SQLite persistence. Great for learning basic CRUD concepts."
    ),
    version="1.0"
)

# ==============================================================================
# SQLITE DATABASE CONFIGURATION & HELPERS
# ==============================================================================

DB_FILE = os.path.join(os.path.dirname(__file__), "tasks.db")

# Default sample tasks for database seeding
DEFAULT_TASKS = [
    {"title": "Learn FastAPI", "done": False},
    {"title": "Build SQLite Database", "done": False},
    {"title": "Master REST APIs", "done": True},
]


@contextmanager
def get_db():
    """
    Context manager for SQLite database connections.
    Ensures row_factory is set to sqlite3.Row for dictionary-like column access,
    commits transactions automatically, and guarantees connection closure.
    """
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    """
    Helper function to convert a sqlite3.Row object into a standard dictionary
    with proper type casting (e.g. converting integer 0/1 to boolean for 'done').
    """
    return {
        "id": row["id"],
        "title": row["title"],
        "done": bool(row["done"])
    }


def init_db():
    """
    Initializes the SQLite database.
    Creates the 'tasks' table if it does not exist and seeds initial sample tasks
    only if the table is completely empty.
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                done BOOLEAN NOT NULL DEFAULT 0
            )
        """)

        cursor.execute("SELECT COUNT(*) FROM tasks")
        count = cursor.fetchone()[0]

        if count == 0:
            cursor.executemany(
                "INSERT INTO tasks (title, done) VALUES (?, ?)",
                [(t["title"], 1 if t["done"] else 0) for t in DEFAULT_TASKS]
            )


@app.on_event("startup")
def startup_event():
    """
    FastAPI startup event trigger to ensure the database and table schema are initialized
    and seeded before accepting incoming API traffic.
    """
    init_db()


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
    Fetch all tasks from SQLite database, optionally filtering them by completion status or search term.
    """
    query = "SELECT id, title, done FROM tasks"
    conditions = []
    params = []

    # Filter tasks by completion status if request parameter 'done' is given
    if done is not None:
        conditions.append("done = ?")
        params.append(1 if done else 0)

    # Filter tasks by keyword search in the title (case-insensitive)
    if search is not None:
        conditions.append("LOWER(title) LIKE ?")
        params.append(f"%{search.strip().lower()}%")

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY id ASC"

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [row_to_dict(row) for row in rows]


@app.get(
    "/tasks/{id}",
    response_model=Task,
    summary="Get single task",
    description="Retrieves details of a specific task by its unique ID. Returns 404 if not found."
)
async def get_task(id: int) -> Any:
    """
    Retrieve one specific task by its unique integer identifier from SQLite database.
    """
    # Reject non-positive IDs
    if id <= 0:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Task ID must be a positive integer"}
        )

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, done FROM tasks WHERE id = ?", (id,))
        row = cursor.fetchone()

        if row:
            return row_to_dict(row)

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
        "Saves a new task into SQLite. Generates the next available unique ID "
        "and sets completion status ('done') to False by default."
    )
)
async def create_task(task_in: TaskCreate) -> Dict[str, Any]:
    """
    Creates and stores a new task in SQLite database.
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO tasks (title, done) VALUES (?, ?)",
            (task_in.title, 0)
        )
        new_id = cursor.lastrowid

    return {
        "id": new_id,
        "title": task_in.title,
        "done": False
    }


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
    Updates specific attributes (title, done) of a target task in SQLite database.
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

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, done FROM tasks WHERE id = ?", (id,))
        existing = cursor.fetchone()

        if not existing:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "Task not found"}
            )

        new_title = task_update.title if task_update.title is not None else existing["title"]
        new_done = task_update.done if task_update.done is not None else bool(existing["done"])

        cursor.execute(
            "UPDATE tasks SET title = ?, done = ? WHERE id = ?",
            (new_title, 1 if new_done else 0, id)
        )

    return {
        "id": id,
        "title": new_title,
        "done": new_done
    }


@app.delete(
    "/tasks/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete task",
    description="Deletes a task by its ID. Returns 204 No Content upon success, 404 if not found."
)
async def delete_task(id: int) -> Response:
    """
    Removes a task from SQLite database storage.
    """
    # Reject non-positive IDs
    if id <= 0:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Task ID must be a positive integer"}
        )

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM tasks WHERE id = ?", (id,))
        row = cursor.fetchone()

        if not row:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "Task not found"}
            )

        cursor.execute("DELETE FROM tasks WHERE id = ?", (id,))
        return Response(status_code=status.HTTP_204_NO_CONTENT)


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
    Calculate summary statistics directly in SQLite using aggregate SQL queries.
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM tasks")
        total = cursor.fetchone()[0] or 0

        cursor.execute("SELECT COUNT(*) FROM tasks WHERE done = 1")
        done_count = cursor.fetchone()[0] or 0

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
    Cleans SQLite database and repopulates the standard starting values.
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM tasks")
        # Reset AUTOINCREMENT counter sequence in SQLite
        cursor.execute("DELETE FROM sqlite_sequence WHERE name = 'tasks'")
        cursor.executemany(
            "INSERT INTO tasks (title, done) VALUES (?, ?)",
            [(t["title"], 1 if t["done"] else 0) for t in DEFAULT_TASKS]
        )

    return {"message": "Tasks reset to default state"}
