"""
Service layer for LLM customer support message triage.
Orchestrates prompt loading, LLM call, JSON parsing, Pydantic validation,
single repair attempt for invalid LLM output, quarantine logging, and kill switch / stub mode.
"""

import os
import json
import logging
from datetime import datetime, timezone
from typing import Tuple, Dict, Any, Optional

from fastapi import HTTPException, status
from pydantic import ValidationError
from openai import (
    APITimeoutError,
    RateLimitError,
    InternalServerError,
    APIStatusError,
    AuthenticationError,
    PermissionDeniedError,
    BadRequestError,
)

from llm.schema import CategoryEnum, UrgencyEnum, TriageResponse
from llm.client import GroqLLMClient, get_llm_config

logger = logging.getLogger("task_api.llm_service")

# Path to prompt template and quarantine log file
PROMPT_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts", "triage-v1.md")
QUARANTINE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs", "quarantine.jsonl")


def load_prompt_template() -> str:
    """Loads prompt template from prompts/triage-v1.md."""
    if os.path.exists(PROMPT_PATH):
        with open(PROMPT_PATH, "r", encoding="utf-8") as f:
            return f.read()
    # Fallback default prompt
    return (
        "Classify the customer support message into JSON with category (billing|bug|feature|other), "
        "urgency (low|normal|high), confidence (0.0-1.0), reason. Message: {customer_message}"
    )


def log_to_quarantine(
    original_output: str,
    repaired_output: Optional[str],
    error_detail: str,
    model: str,
    request_snippet: str
) -> None:
    """Appends an unrepairable LLM failure record to logs/quarantine.jsonl."""
    try:
        os.makedirs(os.path.dirname(QUARANTINE_PATH), exist_ok=True)
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "model": model,
            "original_output": original_output,
            "repaired_output": repaired_output,
            "validation_error": error_detail,
            "request_snippet": request_snippet[:100]
        }
        with open(QUARANTINE_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        logger.warning(f"Quarantined invalid LLM output: {error_detail}")
    except Exception as e:
        logger.error(f"Failed writing to quarantine log: {e}")


def _parse_and_validate(raw_text: str) -> TriageResponse:
    """Parses raw text into JSON and validates against TriageResponse Pydantic schema."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        # Strip markdown code fencing if present
        lines = cleaned.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("Parsed LLM output is not a JSON object")

    return TriageResponse.model_validate(data)


def _execute_stub(text: str) -> TriageResponse:
    """Executes deterministic stub logic when LLM_STUB=1."""
    # Special hooks for testing repair, quarantine, timeout, and HTTP status errors
    if "STUB_TIMEOUT" in text:
        req = MagicMock()
        raise APITimeoutError(request=req)
    if "STUB_429" in text:
        resp = MagicMock()
        resp.request = MagicMock()
        resp.status_code = 429
        raise RateLimitError(message="Rate limit exceeded", response=resp, body=None)
    if "STUB_500" in text:
        resp = MagicMock()
        resp.request = MagicMock()
        resp.status_code = 500
        raise InternalServerError(message="Internal Server Error", response=resp, body=None)
    if "STUB_401" in text:
        resp = MagicMock()
        resp.request = MagicMock()
        resp.status_code = 401
        raise AuthenticationError(message="Invalid API Key", response=resp, body=None)
    if "STUB_403" in text:
        resp = MagicMock()
        resp.request = MagicMock()
        resp.status_code = 403
        raise PermissionDeniedError(message="Permission Denied", response=resp, body=None)

    text_lower = text.lower()

    if any(k in text_lower for k in ["charge", "refund", "billing", "payment", "subscription", "invoice", "receipt"]):
        urgency = UrgencyEnum.HIGH if any(k in text_lower for k in ["twice", "urgent", "immediately"]) else UrgencyEnum.NORMAL
        return TriageResponse(
            category=CategoryEnum.BILLING,
            urgency=urgency,
            confidence=0.96,
            reason="Customer reports a billing or subscription issue."
        )

    if any(k in text_lower for k in ["crash", "bug", "error", "broken", "fail", "misaligned", "issue"]):
        urgency = UrgencyEnum.HIGH if any(k in text_lower for k in ["crash", "500"]) else UrgencyEnum.NORMAL
        return TriageResponse(
            category=CategoryEnum.BUG,
            urgency=urgency,
            confidence=0.92,
            reason="Customer reports a bug or system issue."
        )

    if any(k in text_lower for k in ["feature", "dark mode", "add", "request", "please include", "export", "would be great"]):
        return TriageResponse(
            category=CategoryEnum.FEATURE,
            urgency=UrgencyEnum.LOW,
            confidence=0.90,
            reason="Customer requests a new feature or improvement."
        )

    if any(k in text_lower for k in ["ambiguous", "vague", "maybe", "not sure", "thing"]):
        return TriageResponse(
            category=CategoryEnum.OTHER,
            urgency=UrgencyEnum.LOW,
            confidence=0.35,
            reason="Customer message is ambiguous and lacks context."
        )

    urgency = UrgencyEnum.LOW if any(k in text_lower for k in ["fantastic", "compliment", "thanks", "thank you"]) else UrgencyEnum.NORMAL
    return TriageResponse(
        category=CategoryEnum.OTHER,
        urgency=urgency,
        confidence=0.75,
        reason="General customer support inquiry."
    )



def run_triage(text: str, client: Optional[GroqLLMClient] = None) -> TriageResponse:
    """
    Main triage service entrypoint.
    Executes triage workflow:
      Kill switch check -> Stub check -> Attempt 1 -> (if invalid) Repair attempt -> (if still invalid) Quarantine & HTTP 422.
    """
    config = get_llm_config()

    # 1. Kill Switch Check
    if not config["enabled"]:
        logger.info("LLM is disabled via LLM_ENABLED=false. Returning fallback response.")
        return TriageResponse(
            category=CategoryEnum.OTHER,
            urgency=UrgencyEnum.NORMAL,
            confidence=0.0,
            reason="LLM classification is disabled."
        )

    # 2. Stub Mode Check
    if config["stub"]:
        logger.info("Executing triage in stub mode (LLM_STUB=1).")
        return _execute_stub(text)

    # 3. Real LLM Call Execution
    llm_client = client or GroqLLMClient()
    system_prompt_template = load_prompt_template()
    system_prompt = system_prompt_template.replace("{customer_message}", text)
    user_prompt = f"Classify this customer support message:\n\n{text}"
    model = config["model"]


    # Attempt 1
    raw_attempt1 = ""
    try:
        raw_attempt1, _ = llm_client.generate_completion(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model
        )
        return _parse_and_validate(raw_attempt1)

    except (json.JSONDecodeError, ValueError, ValidationError) as err1:
        logger.warning(f"LLM Attempt 1 produced invalid output: {err1}. Initiating single repair attempt...")
        
        # Repair Attempt Prompt
        repair_user_prompt = (
            f"Your previous response was invalid.\n"
            f"Validation error details: {str(err1)}\n"
            f"Previous output: {raw_attempt1}\n\n"
            f"CRITICAL INSTRUCTIONS FOR REPAIR:\n"
            f"1. Return ONLY a single valid JSON object.\n"
            f"2. Follow the required schema strictly:\n"
            f"   - 'category': one of ['billing', 'bug', 'feature', 'other']\n"
            f"   - 'urgency': one of ['low', 'normal', 'high']\n"
            f"   - 'confidence': float between 0.0 and 1.0\n"
            f"   - 'reason': string\n"
            f"3. Do NOT include markdown code fencing or explanations outside the JSON."
        )

        raw_repair = ""
        try:
            raw_repair, _ = llm_client.generate_completion(
                system_prompt=system_prompt,
                user_prompt=repair_user_prompt,
                model=model
            )
            return _parse_and_validate(raw_repair)

        except (json.JSONDecodeError, ValueError, ValidationError) as err2:
            # Repair attempt also failed: Quarantine and return HTTP 422
            log_to_quarantine(
                original_output=raw_attempt1,
                repaired_output=raw_repair,
                error_detail=f"Attempt 1 error: {err1} | Repair error: {err2}",
                model=model,
                request_snippet=text
            )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="LLM classification response remained invalid after repair attempt."
            )

        except APITimeoutError:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="LLM request timed out during repair attempt."
            )

    except APITimeoutError:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="LLM request timed out."
        )

    except (AuthenticationError, PermissionDeniedError) as err:
        logger.error(f"Authentication/permission error with LLM provider: {type(err).__name__}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="LLM provider authentication failed."
        )

    except (BadRequestError, APIStatusError) as err:
        logger.error(f"Provider API error: {type(err).__name__}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="LLM provider returned an error."
        )
