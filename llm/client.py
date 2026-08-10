"""
Groq LLM Client implementation using OpenAI Python SDK.
Handles connection configuration, 30s timeout, bounded exponential retries for transient errors, and token logging.
"""

import os
import time
import random
import logging
from typing import Tuple, Dict, Any, Optional

from openai import (
    OpenAI,
    APITimeoutError,
    RateLimitError,
    InternalServerError,
    APIStatusError,
    BadRequestError,
    AuthenticationError,
    PermissionDeniedError,
)

logger = logging.getLogger("task_api.llm_client")


def get_llm_config() -> Dict[str, Any]:
    """Reads LLM configuration from environment variables."""
    return {
        "api_key": os.getenv("GROQ_API_KEY", ""),
        "base_url": os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1"),
        "model": os.getenv("LLM_MODEL", "llama-3.3-70b-versatile"),
        "enabled": os.getenv("LLM_ENABLED", "true").lower() in ("true", "1", "t", "yes"),
        "stub": os.getenv("LLM_STUB", "0").lower() in ("true", "1", "t", "yes"),
    }


class GroqLLMClient:
    """OpenAI-compatible Groq LLM client with retry and logging capabilities."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 2
    ):
        self.api_key = api_key or os.getenv("GROQ_API_KEY", "") or "stub-key"
        self.base_url = base_url or os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
        self.timeout = timeout
        self.max_retries = max_retries
        self._client: Optional[OpenAI] = None


    def _get_client(self) -> OpenAI:
        if self._client is None:
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=self.timeout
            )
        return self._client

    def generate_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        model: Optional[str] = None
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Sends completion request to Groq OpenAI-compatible API.
        Applies exponential backoff with jitter for transient failures (Timeout, 429, 500, 502, 503, 504).
        Never retries permanent failures (400, 401, 403).
        Returns tuple of (raw_text_content, usage_metadata_dict).
        """
        client = self._get_client()
        target_model = model or os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
        
        attempt = 0
        backoff = 0.5

        while attempt <= self.max_retries:
            attempt += 1
            start_time = time.time()
            try:
                response = client.chat.completions.create(
                    model=target_model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.1,
                    response_format={"type": "json_object"}
                )
                duration = time.time() - start_time
                content = response.choices[0].message.content or ""
                
                usage_meta: Dict[str, Any] = {
                    "duration_sec": round(duration, 3),
                    "model": target_model
                }
                
                if hasattr(response, "usage") and response.usage:
                    usage_meta.update({
                        "prompt_tokens": getattr(response.usage, "prompt_tokens", None),
                        "completion_tokens": getattr(response.usage, "completion_tokens", None),
                        "total_tokens": getattr(response.usage, "total_tokens", None),
                    })
                
                logger.info(
                    f"LLM call succeeded on attempt {attempt}: model={target_model}, "
                    f"duration={usage_meta['duration_sec']}s, usage={usage_meta.get('total_tokens')}"
                )
                return content, usage_meta

            except (APITimeoutError, RateLimitError, InternalServerError) as e:
                # Transient errors eligible for retry
                if attempt > self.max_retries:
                    raise e
                jitter = random.uniform(0.05, 0.2)
                sleep_time = backoff + jitter
                logger.warning(
                    f"Transient LLM error on attempt {attempt}/{self.max_retries + 1}: {type(e).__name__}. "
                    f"Retrying in {sleep_time:.2f}s..."
                )
                time.sleep(sleep_time)
                backoff *= 2

            except APIStatusError as e:
                status_code = getattr(e, "status_code", 0)
                if status_code in (429, 500, 502, 503, 504) and attempt <= self.max_retries:
                    jitter = random.uniform(0.05, 0.2)
                    sleep_time = backoff + jitter
                    logger.warning(
                        f"Transient HTTP {status_code} error on attempt {attempt}/{self.max_retries + 1}. "
                        f"Retrying in {sleep_time:.2f}s..."
                    )
                    time.sleep(sleep_time)
                    backoff *= 2
                else:
                    # Non-retryable status code or retries exhausted
                    raise e

            except (AuthenticationError, PermissionDeniedError, BadRequestError) as e:
                # Permanent non-retryable errors
                logger.error(f"Non-retryable LLM error: {type(e).__name__}")
                raise e

            except Exception as e:
                raise e

        # Fallback raise if loop exits without returning or raising
        raise RuntimeError("LLM request retries exhausted")
