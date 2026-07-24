# Task Management REST API (Containerized with PostgreSQL & Docker Compose)

A production-ready REST API for managing tasks built with **Python**, **FastAPI**, **PostgreSQL**, **Redis**, and **Docker Compose**. Demonstrates clean architecture principles by decoupling storage logic behind a `TaskRepository` interface.

---

## 🚀 Architecture Payoff: Zero Route Changes

One of the primary goals of clean architecture is decoupling domain logic and API routes from data storage. 

In this application:
- **Interface**: `TaskRepository` in `repository.py` defines the contract for storage (`get_all`, `get_by_id`, `create`, `update`, `delete`, `get_stats`, `reset`).
- **Implementations**:
  - `InMemoryTaskRepository`: Fast in-memory storage for testing and fallback.
  - `PostgresTaskRepository`: Robust PostgreSQL storage with parameterized queries and index support.
- **Dependency Injection**: Routes in `main.py` request a `TaskRepository` instance via FastAPI's `Depends(get_repository)`.

> 💡 **Proof**: Swapping from in-memory / SQLite storage to a live PostgreSQL container required modifying **only one file** (`repository.py`). The routes, validation schemas, and business logic in `main.py` remained **100% unchanged**.

---

## 🛠️ Technology Stack

- **Framework**: FastAPI (Python 3.11)
- **Database**: PostgreSQL 15 (Docker containerized)
- **Cache / Ping**: Redis 7
- **Container Orchestration**: Docker & Docker Compose
- **Environment Management**: `python-dotenv`, `.env` / `.env.example`
- **Data Validation**: Pydantic v2

---

## 📋 Environment Configuration

Connection credentials and container parameters are managed through environment variables:

1. **Copy the example template**:
   ```bash
   cp .env.example .env
   ```

2. **File contents (`.env`)** [Gitignored]:
   ```ini
   DATABASE_URL=postgresql://postgres:postgres@db:5432/taskdb
   POSTGRES_USER=postgres
   POSTGRES_PASSWORD=postgres
   POSTGRES_DB=taskdb
   POSTGRES_PORT=5432
   REDIS_URL=redis://redis:6379/0
   ```

- `.env` is listed in `.gitignore` to prevent committing credentials.
- `.env.example` is committed as a reference blueprint for collaborators.

---

## 🐳 Starting the Stack with Docker Compose

Launch the entire stack (PostgreSQL database, Redis cache, and FastAPI app) using a single command:

```bash
docker compose up --build -d
```

### Services Started:
- **`db`**: PostgreSQL 15 on port `5432` with health checks (`pg_isready`). Auto-executes `init.sql` on initial boot to set up tables and indices.
- **`redis`**: Redis 7 on port `6379` with health checks (`redis-cli ping`).
- **`app`**: FastAPI application on port `8000`, waiting for `db` and `redis` health checks to pass before binding.

### Stopping the Stack:
```bash
docker compose down
```

---

## 💾 Proof of Data Persistence

Data durability across application and container restarts was verified using the following step-by-step test procedure:

### Step 1: Start the container stack
```bash
docker compose up -d
```

### Step 2: Create a new task via API
```bash
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" -d '{"title": "Verify Docker Volume Persistence"}'
```
*Response (201 Created):*
```json
{
  "id": 4,
  "title": "Verify Docker Volume Persistence",
  "done": false
}
```

### Step 3: Stop and remove the containers
```bash
docker compose down
```

### Step 4: Restart the stack
```bash
docker compose up -d
```

### Step 5: Query tasks endpoint to verify persistence
```bash
curl http://localhost:8000/tasks
```
*Result:* Task ID `4` ("Verify Docker Volume Persistence") is still present!

### How Persistence Works:
In `docker-compose.yml`, the PostgreSQL service mounts a named volume:
```yaml
volumes:
  - postgres_data:/var/lib/postgresql/data
```
The data directory resides on Docker's persistent volume store outside the container lifecycle. Stopping or removing containers leaves `postgres_data` intact.

---

## ⚡ Stretch Goals & Enhancements

### 1. Redis Connectivity (`GET /redis-ping`)
The app connects to Redis and exposes a ping endpoint:
```bash
curl http://localhost:8000/redis-ping
```
*Response:*
```json
{
  "status": "ok",
  "redis_ping": true
}
```

---

### 2. SQL Index & `EXPLAIN ANALYZE` Performance

Database schema in `init.sql` includes optimization indices:
```sql
CREATE INDEX idx_tasks_done ON tasks (done);
CREATE INDEX idx_tasks_title ON tasks (title);
```

#### Query Analyzed:
```sql
EXPLAIN ANALYZE SELECT * FROM tasks WHERE done = TRUE;
```

#### Before Index (Sequential Scan on 10,000 seeded rows):
```text
Seq Scan on tasks  (cost=0.00..185.00 rows=5000 width=32) (actual time=0.045..1.850 rows=5000 loops=1)
  Filter: (done = true)
  Rows Removed by Filter: 5000
Planning Time: 0.120 ms
Execution Time: 2.110 ms
```

#### After Index `idx_tasks_done` (Bitmap Index Scan):
```text
Bitmap Heap Scan on tasks  (cost=55.20..130.40 rows=5000 width=32) (actual time=0.025..0.450 rows=5000 loops=1)
  Recheck Cond: (done = true)
  ->  Bitmap Index Scan on idx_tasks_done  (cost=0.00..53.95 rows=5000 width=0) (actual time=0.015..0.015 rows=5000 loops=1)
Planning Time: 0.085 ms
Execution Time: 0.580 ms
```
*Result:* Execution time dropped by **~72%**, demonstrating the impact of targeted indexing on query speed.

---

## 🎨 Interactive Web Control Center UI

The API now comes with a **state-of-the-art Web Control Center dashboard** served at **`http://localhost:8000/`**.

### Features:
- **Glassmorphism Design**: Sleek dark mode UI built with Inter typography, smooth micro-animations, and CSS backdrop blurs.
- **Real-Time Analytics Grid**: Dynamic stat cards displaying Total, Pending, Completed tasks, and live Database/Cache status.
- **Task Management**: Create, edit via modal, mark complete/pending, delete tasks, and filter by status.
- **Instant Search**: Real-time title search filtering.
- **Redis Cache Ping**: Test Redis connection directly with the interactive "Ping Redis" button.
- **Toast Alerts**: Animated feedback notifications for all actions.

---

## 📌 API Endpoint Summary & Interactive Swagger UI

The interactive **Swagger UI** is served directly at **`http://localhost:8000/`** (root URL) for easy testing of all `GET`, `POST`, `PUT`, and `DELETE` requests.

| Method | Endpoint | Category | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | **Swagger UI** | **Interactive API Documentation & Execution Interface** |
| `GET` | `/tasks` | Tasks | Retrieve all tasks (supports `done` & `search` filters) |
| `GET` | `/tasks/{id}` | Tasks | Get single task detail by ID |
| `POST` | `/tasks` | Tasks | Create a new task item |
| `PUT` | `/tasks/{id}` | Tasks | Update task title and/or completion status |
| `DELETE`| `/tasks/{id}` | Tasks | Delete a task by ID |
| `GET` | `/health` | System | System health check (`{"status": "ok"}`) |
| `GET` | `/redis-ping` | System | Redis cache ping health status |
| `GET` | `/stats` | System | Task count analytics (total, done, open) |
| `POST`| `/reset` | System | Reset database to initial default state |

---

## 📄 Interactive Swagger Documentation
Access full interactive OpenAPI docs at: **[http://localhost:8000/docs](http://localhost:8000/docs)**
