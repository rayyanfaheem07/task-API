# JOB CARD: Customer Support Message Triage

## 1. Business Purpose
Classify incoming customer support messages into predefined categories and urgency levels so they can be routed to the appropriate team efficiently.

## 2. Input Specification
- **Endpoint**: `POST /triage`
- **Content-Type**: `application/json`
- **Payload Schema**:
  ```json
  {
    "text": "string, 1-2000 characters"
  }
  ```
- **Validation Rules**:
  - `text` is required and must be a valid string.
  - Surrounding whitespace will be trimmed.
  - Empty or whitespace-only inputs are invalid (HTTP 400).
  - Maximum character length is 2000 (HTTP 400).

## 3. Output Specification
- **Response Schema**:
  ```json
  {
    "category": "billing | bug | feature | other",
    "urgency": "low | normal | high",
    "confidence": 0.95,
    "reason": "Short explanation of classification rationale"
  }
  ```

## 4. Enum Definitions & Allowed Values
- **`category`**:
  - `billing`: Payment, charge, invoice, pricing, subscription, or refund issues.
  - `bug`: System crashes, errors, malfunctioning features, unexpected behavior.
  - `feature`: Requests for new functionality, enhancements, UI changes.
  - `other`: General questions, feedback, or ambiguous queries not fitting above.
- **`urgency`**:
  - `low`: Non-urgent feedback, general inquiries, minor requests.
  - `normal`: Standard questions, non-critical bug reports, routine support.
  - `high`: Service outage, login blocking issues, double charges, severe bugs.

## 5. Confidence Bounds & Uncertainty Rules
- **`confidence`**: Floating-point number between `0.0` and `1.0` inclusive.
- **Uncertainty Rule**:
  - If a message is ambiguous, vague, incomplete, or lacks sufficient context:
    - Set `category` = `"other"`
    - Set `confidence` < `0.5`
- **Strict Constraint**: The model MUST NEVER invent new category or urgency values outside the allowed sets.
