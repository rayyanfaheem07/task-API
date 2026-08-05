"""
Repository Layer for Task Management API
Provides abstract interface and concrete implementations for data storage.
Allows swapping storage implementations (In-Memory, SQLite, PostgreSQL) with zero changes to route handlers.
"""

import abc
import os
import time
import uuid
import datetime
import threading
from typing import List, Dict, Any, Optional
import sqlite3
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

                    CREATE TABLE IF NOT EXISTS jobs (
                        id VARCHAR(36) PRIMARY KEY,
                        prompt TEXT NOT NULL,
                        status VARCHAR(20) NOT NULL DEFAULT 'pending',
                        result TEXT NULL,
                        error TEXT NULL,
                        retries INT NOT NULL DEFAULT 0,
                        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
                    );
                    CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs (status);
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


# ==============================================================================
# JOB REPOSITORY LAYER (ASYNC BACKGROUND JOBS)
# ==============================================================================

class JobRepository(abc.ABC):
    """Abstract Repository interface for AI Background Job storage."""

    @abc.abstractmethod
    def create_job(self, prompt: str, job_id: Optional[str] = None) -> Dict[str, Any]:
        """Create a new job record with status='pending' and retries=0."""
        pass

    @abc.abstractmethod
    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve job details by job_id."""
        pass

    @abc.abstractmethod
    def fetch_next_pending_job(self) -> Optional[Dict[str, Any]]:
        """Fetch the next job in 'pending' status."""
        pass

    @abc.abstractmethod
    def mark_job_processing(self, job_id: str) -> bool:
        """Atomically transition job status from 'pending' to 'processing'. Returns True if updated."""
        pass

    @abc.abstractmethod
    def mark_job_completed(self, job_id: str, result: str) -> bool:
        """Atomically transition job status from 'processing' to 'completed'. Returns True if updated."""
        pass

    @abc.abstractmethod
    def mark_job_failed_or_retry(self, job_id: str, error: str, max_retries: int = 3) -> Dict[str, Any]:
        """Increment retries count. Reverts to 'pending' if retries < max_retries, else 'failed'."""
        pass


class SQLiteJobRepository(JobRepository):
    """SQLite implementation of JobRepository for persistent job storage in tasks.db."""

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            db_path = os.getenv("SQLITE_DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks.db"))
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        conn = self._get_connection()
        try:
            with conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS jobs (
                        id TEXT PRIMARY KEY,
                        prompt TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'pending',
                        result TEXT NULL,
                        error TEXT NULL,
                        retries INTEGER NOT NULL DEFAULT 0,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs (status);")
        finally:
            conn.close()

    def create_job(self, prompt: str, job_id: Optional[str] = None) -> Dict[str, Any]:
        jid = job_id or str(uuid.uuid4())
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        conn = self._get_connection()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO jobs (id, prompt, status, result, error, retries, created_at, updated_at)
                    VALUES (?, ?, 'pending', NULL, NULL, 0, ?, ?);
                    """,
                    (jid, prompt, now_iso, now_iso)
                )
            job = self.get_job(jid)
            if not job:
                raise RuntimeError(f"Failed to create job {jid}")
            return job
        finally:
            conn.close()

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, prompt, status, result, error, retries, created_at, updated_at FROM jobs WHERE id = ?;",
                (job_id,)
            )
            row = cur.fetchone()
            if not row:
                return None
            res = dict(row)
            res["job_id"] = res["id"]
            return res
        finally:
            conn.close()

    def fetch_next_pending_job(self) -> Optional[Dict[str, Any]]:
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, prompt, status, result, error, retries, created_at, updated_at FROM jobs WHERE status = 'pending' ORDER BY created_at ASC LIMIT 1;"
            )
            row = cur.fetchone()
            if not row:
                return None
            res = dict(row)
            res["job_id"] = res["id"]
            return res
        finally:
            conn.close()

    def mark_job_processing(self, job_id: str) -> bool:
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        conn = self._get_connection()
        try:
            with conn:
                cur = conn.execute(
                    "UPDATE jobs SET status = 'processing', updated_at = ? WHERE id = ? AND status = 'pending';",
                    (now_iso, job_id)
                )
                return cur.rowcount > 0
        finally:
            conn.close()

    def mark_job_completed(self, job_id: str, result: str) -> bool:
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        conn = self._get_connection()
        try:
            with conn:
                cur = conn.execute(
                    "UPDATE jobs SET status = 'completed', result = ?, updated_at = ? WHERE id = ? AND status = 'processing';",
                    (result, now_iso, job_id)
                )
                return cur.rowcount > 0
        finally:
            conn.close()

    def mark_job_failed_or_retry(self, job_id: str, error: str, max_retries: int = 3) -> Dict[str, Any]:
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        conn = self._get_connection()
        try:
            with conn:
                cur = conn.cursor()
                cur.execute("SELECT retries FROM jobs WHERE id = ?;", (job_id,))
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"Job {job_id} not found")
                current_retries = row["retries"] + 1
                new_status = "pending" if current_retries < max_retries else "failed"

                conn.execute(
                    """
                    UPDATE jobs
                    SET retries = ?, status = ?, error = ?, updated_at = ?
                    WHERE id = ?;
                    """,
                    (current_retries, new_status, error, now_iso, job_id)
                )
            job = self.get_job(job_id)
            if not job:
                raise RuntimeError(f"Failed to fetch updated job {job_id}")
            return job
        finally:
            conn.close()


InMemoryJobRepository = SQLiteJobRepository


class PostgresJobRepository(JobRepository):
    """PostgreSQL implementation of JobRepository for persistent production background job storage."""

    def __init__(self, db_url: str):
        self.db_url = db_url
        self._init_db()

    def _get_connection(self):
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
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS jobs (
                        id VARCHAR(36) PRIMARY KEY,
                        prompt TEXT NOT NULL,
                        status VARCHAR(20) NOT NULL DEFAULT 'pending',
                        result TEXT NULL,
                        error TEXT NULL,
                        retries INT NOT NULL DEFAULT 0,
                        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
                    );
                    CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs (status);
                """)
            conn.commit()
        finally:
            conn.close()

    def create_job(self, prompt: str, job_id: Optional[str] = None) -> Dict[str, Any]:
        jid = job_id or str(uuid.uuid4())
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO jobs (id, prompt, status, retries)
                    VALUES (%s, %s, 'pending', 0)
                    RETURNING id, prompt, status, result, error, retries, created_at, updated_at;
                    """,
                    (jid, prompt)
                )
                row = cur.fetchone()
                conn.commit()
                res = dict(row)
                res["job_id"] = res["id"]
                if isinstance(res.get("created_at"), datetime.datetime):
                    res["created_at"] = res["created_at"].isoformat()
                if isinstance(res.get("updated_at"), datetime.datetime):
                    res["updated_at"] = res["updated_at"].isoformat()
                return res
        finally:
            conn.close()

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id, prompt, status, result, error, retries, created_at, updated_at FROM jobs WHERE id = %s;", (job_id,))
                row = cur.fetchone()
                if not row:
                    return None
                res = dict(row)
                res["job_id"] = res["id"]
                if isinstance(res.get("created_at"), datetime.datetime):
                    res["created_at"] = res["created_at"].isoformat()
                if isinstance(res.get("updated_at"), datetime.datetime):
                    res["updated_at"] = res["updated_at"].isoformat()
                return res
        finally:
            conn.close()

    def fetch_next_pending_job(self) -> Optional[Dict[str, Any]]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id, prompt, status, result, error, retries, created_at, updated_at FROM jobs WHERE status = 'pending' ORDER BY created_at ASC LIMIT 1;")
                row = cur.fetchone()
                if not row:
                    return None
                res = dict(row)
                res["job_id"] = res["id"]
                if isinstance(res.get("created_at"), datetime.datetime):
                    res["created_at"] = res["created_at"].isoformat()
                if isinstance(res.get("updated_at"), datetime.datetime):
                    res["updated_at"] = res["updated_at"].isoformat()
                return res
        finally:
            conn.close()

    def mark_job_processing(self, job_id: str) -> bool:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                # Atomic state transition from pending -> processing
                cur.execute(
                    "UPDATE jobs SET status = 'processing', updated_at = CURRENT_TIMESTAMP WHERE id = %s AND status = 'pending' RETURNING id;",
                    (job_id,)
                )
                row = cur.fetchone()
                conn.commit()
                return bool(row)
        finally:
            conn.close()

    def mark_job_completed(self, job_id: str, result: str) -> bool:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                # Atomic state transition from processing -> completed (ensures completed jobs are never overwritten)
                cur.execute(
                    "UPDATE jobs SET status = 'completed', result = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s AND status = 'processing' RETURNING id;",
                    (result, job_id)
                )
                row = cur.fetchone()
                conn.commit()
                return bool(row)
        finally:
            conn.close()

    def mark_job_failed_or_retry(self, job_id: str, error: str, max_retries: int = 3) -> Dict[str, Any]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT retries FROM jobs WHERE id = %s;", (job_id,))
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"Job {job_id} not found")
                current_retries = row["retries"] + 1
                new_status = "pending" if current_retries < max_retries else "failed"

                cur.execute(
                    """
                    UPDATE jobs
                    SET retries = %s, status = %s, error = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                    RETURNING id, prompt, status, result, error, retries, created_at, updated_at;
                    """,
                    (current_retries, new_status, error, job_id)
                )
                updated_row = cur.fetchone()
                conn.commit()
                res = dict(updated_row)
                res["job_id"] = res["id"]
                if isinstance(res.get("created_at"), datetime.datetime):
                    res["created_at"] = res["created_at"].isoformat()
                if isinstance(res.get("updated_at"), datetime.datetime):
                    res["updated_at"] = res["updated_at"].isoformat()
                return res
        finally:
            conn.close()


_job_repo_instance: Optional[JobRepository] = None

def get_job_repository() -> JobRepository:
    """
    Factory function to select and instantiate the appropriate JobRepository implementation.
    Reads DATABASE_URL from environment; if set to PostgreSQL, returns PostgresJobRepository.
    Otherwise falls back to SQLiteJobRepository.
    Uses a singleton instance to preserve state across requests.
    """
    global _job_repo_instance
    if _job_repo_instance is not None:
        return _job_repo_instance

    db_url = os.getenv("DATABASE_URL")
    if db_url and (db_url.startswith("postgresql://") or db_url.startswith("postgres://")):
        try:
            _job_repo_instance = PostgresJobRepository(db_url)
            return _job_repo_instance
        except Exception as e:
            print(f"Warning: PostgreSQL connection failed for jobs ({e}). Falling back to SQLiteJobRepository.")

    _job_repo_instance = SQLiteJobRepository()
    return _job_repo_instance

