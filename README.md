# FastAPI + Supabase Authentication API & AI Triage

A production-quality REST API built with **Python 3.10+**, **FastAPI**, **Supabase Authentication**, and **Groq LLM Integration**. Demonstrates clean modular architecture, JWT token verification, reusable authentication dependencies, background jobs, PDF report generation, and AI-powered customer support message triage (`POST /triage`).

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
├── llm/                      # Week 7 LLM Integration Module
│   ├── __init__.py           # LLM package initializer
│   ├── client.py             # Groq LLM client (OpenAI SDK, timeouts, retries, usage logging)
│   ├── schema.py             # Pydantic request & response schemas and Enums
│   └── service.py            # Triage workflow service (validation, repair, quarantine, kill switch, stub mode)
│
├── prompts/
│   └── triage-v1.md          # Production system prompt template for customer support triage
│
├── evals/
│   ├── cases.json            # 8 labeled test evaluation cases
│   └── run_eval.py           # Evaluation runner calculating actual accuracy
│
├── logs/
│   └── quarantine.jsonl      # Log file storing unrepairable LLM outputs
│
├── triage_routes.py          # POST /triage router definition
├── JOB-CARD.md               # Business & technical job card for AI Triage
├── test_triage.py            # Automated test suite (16 test scenarios, $0 cost)
├── test_workflow.py          # Background worker & job workflow tests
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
- `reportlab >= 3.6.0`
- `openai >= 1.0.0`

---

## 🤖 Week 7: Put an LLM Behind Your API (`POST /triage`)

The `POST /triage` endpoint takes a customer support message and asks a Groq LLM to classify it into structured categories and urgency levels.

> [!IMPORTANT]
> This is **NOT** a chatbot. It is a single, structured workflow step where the LLM response is strictly parsed and validated using Pydantic before being returned.

### 1. Request & Response Example

#### Request: `POST /triage`
```json
{
  "text": "I was charged twice for my subscription!"
}
```

#### Response (HTTP 200 OK):
```json
{
  "category": "billing",
  "urgency": "high",
  "confidence": 0.96,
  "reason": "Customer reports a billing or subscription issue."
}
```

### 2. Category & Urgency Enums
- **Allowed Categories**: `billing`, `bug`, `feature`, `other`
- **Allowed Urgency Levels**: `low`, `normal`, `high`
- **Confidence Bounds**: `0.0` to `1.0` inclusive
- **Uncertainty Rule**: If a message is ambiguous or vague, the system returns `category = "other"` with `confidence < 0.5`.

---

## 💰 $0 Cost Setup & Groq LLM Configuration

The implementation uses **Groq**'s free-tier OpenAI-compatible API (`https://api.groq.com/openai/v1`).

### Environment Configuration (`.env`)

```env
# Groq LLM Settings
GROQ_API_KEY=<your-groq-api-key>
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=llama-3.3-70b-versatile
LLM_ENABLED=true
LLM_STUB=1
```

> [!NOTE]
> All automated tests execute with `LLM_STUB=1` or unit mocks. Automated testing makes **$0** in real LLM calls.

---

## ⚡ Key Reliability & Resilience Features

### 1. Stub Mode (`LLM_STUB=1`)
When `LLM_STUB=1`, the endpoint produces realistic, deterministic triage results locally without making network calls to Groq.

### 2. Kill Switch (`LLM_ENABLED=false`)
When `LLM_ENABLED=false`, the endpoint immediately returns a safe fallback object without invoking Groq:
```json
{
  "category": "other",
  "urgency": "normal",
  "confidence": 0.0,
  "reason": "LLM classification is disabled."
}
```

### 3. Explicit 30-Second Timeout
Groq API requests enforce an explicit 30-second timeout. If exceeded, the endpoint returns `HTTP 504 Gateway Timeout`.

### 4. Bounded Exponential Retries
Transient errors (Timeout, HTTP 429 Rate Limits, HTTP 500, 502, 503, 504) are automatically retried with exponential backoff and random jitter up to 2 times. Permanent errors (HTTP 400, 401 Authentication, 403 Forbidden) fail immediately without retrying.

### 5. Output Validation, Repair & Quarantine
1. **Attempt 1**: LLM raw output is parsed as JSON and validated against Pydantic schema (`TriageResponse`).
2. **Repair Attempt**: If output is invalid JSON or fails Pydantic schema validation, the system performs **EXACTLY ONE** repair attempt, providing error feedback to the model.
3. **Quarantine (`logs/quarantine.jsonl`)**: If the repaired output is still invalid, the raw responses and validation errors are logged to `logs/quarantine.jsonl` and the endpoint returns `HTTP 422 Unprocessable Entity`. No raw LLM outputs or credentials are returned to the user.

---

## 🧪 Testing & Evaluation

### 1. Run Automated Test Suite
Runs 16 comprehensive automated tests ($0 cost):
```bash
python test_triage.py
```

### 2. Run Triage Evaluation Runner
Evaluates 8 labeled dataset cases against the triage service:
```bash
python evals/run_eval.py
```

### 3. Windows `curl` Test Command
Start the application server (`python run.py`) and test via Windows Command Prompt / PowerShell:

```cmd
curl -X POST http://localhost:8000/triage ^
  -H "Content-Type: application/json" ^
  -d "{\"text\":\"I was charged twice for my subscription\"}"
```

---

## 📑 API Endpoints Summary

| Method | Endpoint | Description | Success | Error Codes |
|---|---|---|---|---|
| `POST` | `/triage` | Classify customer support message (AI Triage) | `200 OK` | `400 Bad Request`, `422 Unprocessable`, `504 Timeout` |
| `POST` | `/ai/generate` | Submit async AI prompt generation job | `202 Accepted` | `400 Bad Request` |
| `POST` | `/reports/generate` | Submit async PDF report generation job | `202 Accepted` | `500 Server Error` |
| `GET` | `/jobs/{job_id}` | Query background job status & results | `200 OK` | `404 Not Found` |
| `POST` | `/auth/signup` | Register new user via Supabase | `201 Created` | `400 Bad Request` |
| `POST` | `/auth/login` | Authenticate user & receive JWT | `200 OK` | `400 Bad Request`, `401 Unauthorized` |
| `POST` | `/auth/logout` | Invalidate active user session | `204 No Content` | `401 Unauthorized` |
| `GET` | `/public/info` | Access public welcome info | `200 OK` | - |
| `GET` | `/protected/profile` | Access current user profile | `200 OK` | `401 Unauthorized` |
| `GET` | `/protected/dashboard` | Access protected dashboard metrics | `200 OK` | `401 Unauthorized` |
