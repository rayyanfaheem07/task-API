# FastAPI + Supabase Authentication API

A production-quality REST API built with **Python 3.10+**, **FastAPI**, and **Supabase Authentication**. This project demonstrates clean modular architecture, JWT token verification, reusable authentication dependencies, interactive Swagger UI authorization, and error handling.

---

## 📁 Project Structure

```
project/
│
├── app/
│   ├── __init__.py           # Package initializer
│   ├── main.py               # FastAPI application setup & exception handlers
│   ├── auth.py               # Signup, Login, and Logout auth routes
│   ├── dependencies.py       # Reusable JWT authentication dependency
│   ├── supabase_client.py    # Official Supabase client initialization
│   ├── routes.py             # Public & Protected application routes
│   └── models.py             # Pydantic data schemas & validators
│
├── .env.example              # Template for environment variables
├── .env                      # Local environment configuration (Git-ignored)
├── .gitignore                # Git ignore rule definitions
├── requirements.txt          # Project dependencies list
├── README.md                 # Documentation and API guide
└── run.py                    # Application launcher script
```

---

## 🛠️ Requirements & Dependencies (`requirements.txt`)

- `python >= 3.10`
- `fastapi >= 0.100.0`
- `uvicorn[standard] >= 0.20.0`
- `supabase >= 2.0.0`
- `python-dotenv >= 1.0.0`
- `pydantic[email] >= 2.0.0`
- `gotrue >= 2.0.0`

---

## ⚙️ Environment Setup & Supabase Configuration

### 1. Creating a Supabase Project
1. Navigate to [Supabase Console](https://supabase.com/dashboard) and sign in.
2. Click **New Project** and select your organization.
3. Enter a project **Name**, set a secure **Database Password**, and select a region.
4. Click **Create new project** and wait for deployment to complete.

### 2. Locating Project URL and Anon Key
1. In your Supabase project dashboard, click the ⚙️ **Project Settings** icon (gear icon in the sidebar).
2. Go to the **API** tab under **Configuration**.
3. Under **Project API keys**, locate:
   - **Project URL**: e.g., `https://xyzcompany.supabase.co`
   - **anon / public Key**: e.g., `eyJhbGciOiJIUzI1NiIsIn...`

### 3. Setting Up `.env`
Copy `.env.example` to create `.env`:

```bash
cp .env.example .env
```

Paste your Supabase credentials into `.env`:

```env
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_KEY=your-supabase-anon-key
PORT=8000
```

> [!IMPORTANT]
> `.env` is automatically ignored by Git (configured in `.gitignore`) to prevent accidental leaks of sensitive credentials.

---

## 🚀 Installation & Running Locally

### 1. Create Virtual Environment & Install Dependencies
```bash
# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Start the Server
Run using the launcher script:
```bash
python run.py
```

Or run directly with `uvicorn`:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at `http://localhost:8000`.

---

## 📑 API Endpoints Summary

| Method | Endpoint | Auth Required | Description | Success Code | Error Codes |
|---|---|---|---|---|---|
| `POST` | `/auth/signup` | ❌ No | Register new user via Supabase | `201 Created` | `400 Bad Request` |
| `POST` | `/auth/login` | ❌ No | Authenticate user & get JWT tokens | `200 OK` | `400 Bad Request`, `401 Unauthorized` |
| `POST` | `/auth/logout` | ✅ Yes | Invalidate session / log out user | `204 No Content` | `401 Unauthorized` |
| `GET` | `/public/info` | ❌ No | Access public welcome message | `200 OK` | - |
| `GET` | `/protected/profile` | ✅ Yes | Access current user profile | `200 OK` | `401 Unauthorized` |
| `GET` | `/protected/dashboard` | ✅ Yes | Access protected dashboard data | `200 OK` | `401 Unauthorized` |

---

## 🔒 Authentication Flow

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant API as FastAPI Server
    participant Supabase as Supabase Auth

    Note over Client, Supabase: 1. Signup & Login Flow
    Client->>API: POST /auth/login {email, password}
    API->>Supabase: supabase.auth.sign_in_with_password()
    Supabase-->>API: AuthResponse (access_token, refresh_token)
    API-->>Client: 200 OK {access_token, refresh_token}

    Note over Client, Supabase: 2. Accessing Protected Route
    Client->>API: GET /protected/profile (Header: Authorization: Bearer <token>)
    API->>API: Extract Bearer token via get_current_user dependency
    API->>Supabase: supabase.auth.get_user(token)
    Supabase-->>API: UserResponse (id, email, created_at)
    API-->>Client: 200 OK {id, email, created_at}

    Note over Client, Supabase: 3. Logout Flow
    Client->>API: POST /auth/logout (Header: Authorization: Bearer <token>)
    API->>Supabase: supabase.auth.sign_out()
    API-->>Client: 204 No Content
```

---

## 🎨 Interactive Swagger UI (`/docs`)

FastAPI includes built-in Swagger UI at `http://localhost:8000/docs`.

### How to use Swagger Authentication:
1. Open `http://localhost:8000/docs` in your browser.
2. Click the **Authorize 🔓** button at the top right of the Swagger UI.
3. Perform a `POST /auth/login` request to receive an `access_token`.
4. Copy the `access_token` and paste it into the Swagger Authorization modal value input box.
5. Click **Authorize** and then **Close**.
6. Protected endpoints (`/protected/profile`, `/protected/dashboard`, `/auth/logout`) now display a **Locked 🔒** icon and can be tested directly from Swagger.

```
[ Swagger UI Screenshot Placeholder ]
+-------------------------------------------------------------------+
|  FastAPI + Supabase Auth API                            [Authorize 🔒] |
|                                                                   |
|  POST  /auth/signup      Register user                            |
|  POST  /auth/login       Login user                               |
|  POST  /auth/logout      Logout current user               🔒     |
|  GET   /public/info      Public welcome message                   |
|  GET   /protected/profile Protected user profile           🔒     |
|  GET   /protected/dashboard Protected dashboard           🔒     |
+-------------------------------------------------------------------+
```

---

## 🧪 Testing Endpoints with `curl`

### 1. Signup (`POST /auth/signup`)
```bash
curl -X POST "http://localhost:8000/auth/signup" \
     -H "Content-Type: application/json" \
     -d '{"email": "user@example.com", "password": "SecurePassword123!"}'
```

### 2. Login (`POST /auth/login`)
```bash
curl -X POST "http://localhost:8000/auth/login" \
     -H "Content-Type: application/json" \
     -d '{"email": "user@example.com", "password": "SecurePassword123!"}'
```
*Expected output:*
```json
{
  "access_token": "eyJhbGci...",
  "refresh_token": "v1.mc..."
}
```

### 3. Public Route (`GET /public/info`)
```bash
curl -X GET "http://localhost:8000/public/info"
```

### 4. Protected Profile Route (`GET /protected/profile`)
```bash
curl -X GET "http://localhost:8000/protected/profile" \
     -H "Authorization: Bearer <YOUR_ACCESS_TOKEN>"
```

### 5. Protected Dashboard Route (`GET /protected/dashboard`)
```bash
curl -X GET "http://localhost:8000/protected/dashboard" \
     -H "Authorization: Bearer <YOUR_ACCESS_TOKEN>"
```

### 6. Logout Route (`POST /auth/logout`)
```bash
curl -X POST "http://localhost:8000/auth/logout" \
     -H "Authorization: Bearer <YOUR_ACCESS_TOKEN>"
```

---

## 🐙 GitHub Setup Instructions

```bash
# Initialize Git repository (if not already initialized)
git init

# Add remote origin
git remote add origin https://github.com/your-username/fastapi-supabase-auth.git

# Stage all files (.env is automatically ignored)
git add .

# Commit changes
git commit -m "feat: complete FastAPI Supabase Auth project"

# Push to GitHub
git push -u origin main
```
