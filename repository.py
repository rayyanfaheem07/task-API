"""
Repository Layer for Task Management API
Provides abstract interface and concrete implementations for data storage.
Allows swapping storage implementations (In-Memory, SQLite, PostgreSQL) with zero changes to route handlers.
"""

import abc
import os
import time
from typing import List, Dict, Any, Optional
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

DEFAULT_TASKS = [
    {"title": "Learn FastAPI", "done": False},
    {"title": "Build SQLite Database", "done": False},
    {"title": "Master REST APIs", "done": True},
]


class TaskRepository(abc.ABC):
    """Abstract Repository interface for Task storage."""

    @abc.abstractmethod
    def get_all(self, done: Optional[bool] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieve tasks matching optional status and title search filters."""
        pass

    @abc.abstractmethod
    def get_by_id(self, task_id: int) -> Optional[Dict[str, Any]]:
        """Fetch a single task by ID."""
        pass

    @abc.abstractmethod
    def create(self, title: str) -> Dict[str, Any]:
        """Create a new task with given title."""
        pass

    @abc.abstractmethod
    def update(self, task_id: int, title: Optional[str] = None, done: Optional[bool] = None) -> Optional[Dict[str, Any]]:
        """Update an existing task's title and/or done status."""
        pass

    @abc.abstractmethod
    def delete(self, task_id: int) -> bool:
        """Delete task by ID. Return True if deleted, False if not found."""
        pass

    @abc.abstractmethod
    def get_stats(self) -> Dict[str, int]:
        """Return total, done, and open task counts."""
        pass

    @abc.abstractmethod
    def reset(self) -> None:
        """Reset task dataset to initial default state."""
        pass


class InMemoryTaskRepository(TaskRepository):
    """In-memory implementation of TaskRepository for testing and fallback."""

    def __init__(self):
        self._tasks: Dict[int, Dict[str, Any]] = {}
        self._counter = 1
        self.reset()

    def get_all(self, done: Optional[bool] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
        results = list(self._tasks.values())
        if done is not None:
            results = [t for t in results if t["done"] == done]
        if search is not None:
            s_clean = search.strip().lower()
            results = [t for t in results if s_clean in t["title"].lower()]
        results.sort(key=lambda x: x["id"])
        return results

    def get_by_id(self, task_id: int) -> Optional[Dict[str, Any]]:
        return self._tasks.get(task_id)

    def create(self, title: str) -> Dict[str, Any]:
        task = {
            "id": self._counter,
            "title": title,
            "done": False
        }
        self._tasks[self._counter] = task
        self._counter += 1
        return task

    def update(self, task_id: int, title: Optional[str] = None, done: Optional[bool] = None) -> Optional[Dict[str, Any]]:
        if task_id not in self._tasks:
            return None
        task = self._tasks[task_id]
        if title is not None:
            task["title"] = title
        if done is not None:
            task["done"] = done
        return task

    def delete(self, task_id: int) -> bool:
        if task_id in self._tasks:
            del self._tasks[task_id]
            return True
        return False

    def get_stats(self) -> Dict[str, int]:
        total = len(self._tasks)
        done_count = sum(1 for t in self._tasks.values() if t["done"])
        return {
            "total": total,
            "done": done_count,
            "open": total - done_count
        }

    def reset(self) -> None:
        self._tasks.clear()
        self._counter = 1
        for item in DEFAULT_TASKS:
            self.create(item["title"])
            if item["done"]:
                self._tasks[self._counter - 1]["done"] = True


class PostgresTaskRepository(TaskRepository):
    """PostgreSQL implementation of TaskRepository for robust persistent storage."""

    def __init__(self, db_url: str):
        self.db_url = db_url
        self._init_db()

    def _get_connection(self):
        """Creates and returns a connection to PostgreSQL, retrying during container startup."""
        max_retries = 3
        delay = 1
        for attempt in range(max_retries):
            try:
                conn = psycopg2.connect(self.db_url, cursor_factory=RealDictCursor, connect_timeout=3)
                return conn
            except psycopg2.OperationalError as err:
                if attempt == max_retries - 1:
                    raise err
                time.sleep(delay)

    def _init_db(self):
        """Initializes PostgreSQL table schema and seeds initial data if table is empty."""
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS tasks (
                        id SERIAL PRIMARY KEY,
                        title VARCHAR(255) NOT NULL,
                        done BOOLEAN NOT NULL DEFAULT FALSE,
                        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
                    );
                    CREATE INDEX IF NOT EXISTS idx_tasks_done ON tasks (done);
                    CREATE INDEX IF NOT EXISTS idx_tasks_title ON tasks (title);
                """)
                cur.execute("SELECT COUNT(*) as cnt FROM tasks;")
                row = cur.fetchone()
                if row and row["cnt"] == 0:
                    for task in DEFAULT_TASKS:
                        cur.execute(
                            "INSERT INTO tasks (title, done) VALUES (%s, %s);",
                            (task["title"], task["done"])
                        )
            conn.commit()
        finally:
            conn.close()

    def get_all(self, done: Optional[bool] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                query = "SELECT id, title, done FROM tasks"
                conditions = []
                params = []

                if done is not None:
                    conditions.append("done = %s")
                    params.append(done)

                if search is not None:
                    conditions.append("LOWER(title) LIKE %s")
                    params.append(f"%{search.strip().lower()}%")

                if conditions:
                    query += " WHERE " + " AND ".join(conditions)

                query += " ORDER BY id ASC;"
                cur.execute(query, params)
                rows = cur.fetchall()
                return [dict(row) for row in rows]
        finally:
            conn.close()

    def get_by_id(self, task_id: int) -> Optional[Dict[str, Any]]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id, title, done FROM tasks WHERE id = %s;", (task_id,))
                row = cur.fetchone()
                return dict(row) if row else None
        finally:
            conn.close()

    def create(self, title: str) -> Dict[str, Any]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO tasks (title, done) VALUES (%s, %s) RETURNING id, title, done;",
                    (title, False)
                )
                row = cur.fetchone()
                conn.commit()
                return dict(row)
        finally:
            conn.close()

    def update(self, task_id: int, title: Optional[str] = None, done: Optional[bool] = None) -> Optional[Dict[str, Any]]:
        existing = self.get_by_id(task_id)
        if not existing:
            return None

        new_title = title if title is not None else existing["title"]
        new_done = done if done is not None else existing["done"]

        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE tasks SET title = %s, done = %s WHERE id = %s RETURNING id, title, done;",
                    (new_title, new_done, task_id)
                )
                row = cur.fetchone()
                conn.commit()
                return dict(row)
        finally:
            conn.close()

    def delete(self, task_id: int) -> bool:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM tasks WHERE id = %s RETURNING id;", (task_id,))
                row = cur.fetchone()
                conn.commit()
                return bool(row)
        finally:
            conn.close()

    def get_stats(self) -> Dict[str, int]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) as total, COUNT(*) FILTER (WHERE done = TRUE) as done_cnt FROM tasks;")
                row = cur.fetchone()
                total = row["total"] or 0
                done_cnt = row["done_cnt"] or 0
                return {
                    "total": total,
                    "done": done_cnt,
                    "open": total - done_cnt
                }
        finally:
            conn.close()

    def reset(self) -> None:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE TABLE tasks RESTART IDENTITY;")
                for task in DEFAULT_TASKS:
                    cur.execute(
                        "INSERT INTO tasks (title, done) VALUES (%s, %s);",
                        (task["title"], task["done"])
                    )
                conn.commit()
        finally:
            conn.close()


_repo_instance: Optional[TaskRepository] = None

def get_repository() -> TaskRepository:
    """
    Factory function to select and instantiate the appropriate TaskRepository implementation.
    Reads DATABASE_URL from environment; if set to PostgreSQL, returns PostgresTaskRepository.
    Otherwise falls back to InMemoryTaskRepository.
    Uses a singleton instance to preserve state across requests.
    """
    global _repo_instance
    if _repo_instance is not None:
        return _repo_instance

    db_url = os.getenv("DATABASE_URL")
    if db_url and (db_url.startswith("postgresql://") or db_url.startswith("postgres://")):
        try:
            _repo_instance = PostgresTaskRepository(db_url)
            return _repo_instance
        except Exception as e:
            print(f"Warning: PostgreSQL connection failed ({e}). Falling back to InMemoryTaskRepository.")

    _repo_instance = InMemoryTaskRepository()
    return _repo_instance

