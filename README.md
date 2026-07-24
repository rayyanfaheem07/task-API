# Task Management CRUD API

A clean, modern REST API that manages a to-do list built using Python 3.10+, FastAPI, and SQLite database storage.

## Description

This project provides a robust, professional backend boilerplate for a simple Task Management application. It showcases key concepts of developing REST APIs in Python using **FastAPI**, **Pydantic**, and standard SQL queries via Python's built-in **`sqlite3`** library. 

It handles complete CRUD actions, custom request and type validation, structured error responses, endpoint documentation with Swagger, and supplementary task statistics and state-reset functionality.

## Features

- **SQLite Database Storage**: Uses built-in `sqlite3` to manage task state (`tasks.db`) with full database persistence.
- **Task Resource CRUD**: Fully implemented Create, Read, Update, and Delete endpoints backed by standard SQL queries.
- **Request Input Validation**: Checks for missing fields, empty titles, whitespace-only entries, invalid path ID values, and incorrect datatypes.
- **Custom Error Interceptor**: Maps default validation schemas to custom-formatted `400 Bad Request` JSON payloads: `{"error": "<message>"}`.
- **Swagger Interactive Documentation**: Automatically accessible out-of-the-box.
- **Bonus Endpoints Included**: 
  - Filtering by done status (`GET /tasks?done=true`)
  - Title keyword search (`GET /tasks?search=milk`)
  - Comprehensive task analytics stats (`GET /stats`)
  - Storage reset trigger (`POST /reset`)

## Tech Stack

- **Language**: Python 3.10+
- **Framework**: FastAPI
- **Database**: SQLite 3 (Python standard library `sqlite3`)
- **Web Server**: Uvicorn
- **Data Validation**: Pydantic v2

---

## Installation & Setup

Follow these simple steps to configure and run the application locally:

### 1. Create a Virtual Environment

Navigate to the project root directory in your terminal and run:

```bash
# On Windows
python -m venv .venv
.venv\Scripts\activate

# On macOS/Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies

Install the requirements from the `requirements.txt` file:

```bash
pip install -r requirements.txt
```

### 3. Run the API Server

Launch the server using Uvicorn with auto-reload enabled:

```bash
uvicorn main:app --reload
```

The server should start running at `http://127.0.0.1:8000`.

### 4. Open Swagger Interactive Docs

Navigate to the following URL in your web browser to test all endpoints:
👉 **[http://localhost:8000/docs](http://localhost:8000/docs)**

---

## API Endpoint Table

| Method | Route | Description |
| :--- | :--- | :--- |
| **GET** | `/` | Returns Task API metadata details (version, endpoints) |
| **GET** | `/health` | Health check to confirm server is online |
| **GET** | `/tasks` | Retrieves all tasks. Supports filtering query params (`done`, `search`) |
| **GET** | `/tasks/{id}` | Retrieves a single task detail by ID |
| **POST** | `/tasks` | Creates a new task. Generates automatic ID |
| **PUT** | `/tasks/{id}` | Updates task details (title and/or done status) |
| **DELETE**| `/tasks/{id}` | Deletes a task by ID |
| **GET** | `/stats` | **(Bonus)** Returns count stats: total, completed (done), open tasks |
| **POST**| `/reset` | **(Bonus)** Resets tasks list back to the default task list |

---

## Expected Status Codes

- **200 OK**: Request succeeded and returned appropriate payload.
- **201 Created**: Resource creation succeeded.
- **204 No Content**: Deletion succeeded (no return payload body).
- **400 Bad Request**: Input validation failed (e.g. invalid string, empty title, invalid ID format).
- **404 Not Found**: Resource with requested ID does not exist.

---

## Example Requests & Responses

### 1. Root Metadata (`GET /`)
**Response:**
```json
{
  "name": "Task API",
  "version": "1.0",
  "endpoints": [
    "/tasks"
  ]
}
```

### 2. Create Task (`POST /tasks`)
**Request Body:**
```json
{
  "title": "Buy Milk"
}
```
**Response (201 Created):**
```json
{
  "id": 4,
  "title": "Buy Milk",
  "done": false
}
```

### 3. Validation Error Example (Empty Title)
**Request Body:**
```json
{
  "title": "   "
}
```
**Response (400 Bad Request):**
```json
{
  "error": "Title is required"
}
```

### 4. Get Task Stats (`GET /stats`)
**Response (200 OK):**
```json
{
  "total": 3,
  "done": 1,
  "open": 2
}
```

---

## Project Structure

```text
task-api/
│
├── main.py            # API logic, schemas, endpoints, SQLite queries, and error validation handlers
├── tasks.db           # SQLite database file (created automatically on startup)
├── requirements.txt   # Third-party dependency definitions
├── README.md          # Project documentation
├── .gitignore         # Version control ignore definitions
└── screenshots/       # Documentation screenshots
      swagger.png      # Interactive Swagger UI screenshot
```

---

## Interactive Swagger UI Documentation Screenshot

Below is a preview of the interactive FastAPI Swagger interface:

![Swagger UI Documentation](screenshots/swagger.png)
