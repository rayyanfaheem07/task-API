"""
Comprehensive Automated Test Suite for Week 7 LLM Triage Feature (POST /triage).
Guarantees $0 real LLM API cost by utilizing stub mode, mocks, and TestClient.

Tests:
 1. Valid billing request
 2. Valid bug request
 3. Valid feature request
 4. Valid other request
 5. Empty text / whitespace input (HTTP 400)
 6. Text over 2000 characters (HTTP 400)
 7. Invalid LLM JSON output handling
 8. Successful output repair flow (HTTP 200)
 9. Failed repair flow (HTTP 422 + quarantine logging)
10. LLM_ENABLED=false kill switch fallback (HTTP 200)
11. Explicit 30s LLM request timeout (HTTP 504)
12. Transient HTTP 429 retry behavior
13. Transient HTTP 5xx retry behavior
14. Permanent HTTP 401 authentication error (no retry)
15. Permanent HTTP 403 permission error (no retry)
16. Regression verification for existing API endpoints (/tasks, /health, /ai/generate)
"""

import os
import sys
import json
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from openai import (
    APITimeoutError,
    RateLimitError,
    InternalServerError,
    AuthenticationError,
    PermissionDeniedError,
)

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from main import app
from llm.client import GroqLLMClient

from llm.schema import TriageResponse, CategoryEnum, UrgencyEnum
from llm.service import run_triage, QUARANTINE_PATH

client = TestClient(app)


def make_mock_error_resp(status_code: int = 500):
    resp = MagicMock()
    resp.request = MagicMock()
    resp.status_code = status_code
    return resp


class TestTriageEndpoint(unittest.TestCase):

    def setUp(self):
        # Force LLM_STUB=1 and LLM_ENABLED=true by default for tests
        os.environ["LLM_STUB"] = "1"
        os.environ["LLM_ENABLED"] = "true"

    def test_01_valid_billing_request(self):
        res = client.post("/triage", json={"text": "I was charged twice for my subscription!"})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["category"], "billing")
        self.assertEqual(data["urgency"], "high")
        self.assertGreaterEqual(data["confidence"], 0.0)
        self.assertLessEqual(data["confidence"], 1.0)
        self.assertIn("reason", data)

    def test_02_valid_bug_request(self):
        res = client.post("/triage", json={"text": "The app crashes every time I upload a photo."})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["category"], "bug")
        self.assertEqual(data["urgency"], "high")
        self.assertIn("reason", data)

    def test_03_valid_feature_request(self):
        res = client.post("/triage", json={"text": "Please add a dark mode theme option to settings."})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["category"], "feature")
        self.assertEqual(data["urgency"], "low")

    def test_04_valid_other_request(self):
        res = client.post("/triage", json={"text": "Just wanted to compliment your great customer service."})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["category"], "other")

    def test_05_empty_or_whitespace_text_input(self):
        res_empty = client.post("/triage", json={"text": ""})
        self.assertEqual(res_empty.status_code, 400)

        res_space = client.post("/triage", json={"text": "   \n\t  "})
        self.assertEqual(res_space.status_code, 400)

        res_missing = client.post("/triage", json={})
        self.assertEqual(res_missing.status_code, 400)

    def test_06_text_over_2000_characters(self):
        long_text = "a" * 2001
        res = client.post("/triage", json={"text": long_text})
        self.assertEqual(res.status_code, 400)

    def test_07_invalid_llm_json_triggers_repair_attempt(self):
        # Disabling stub mode for mock testing
        os.environ["LLM_STUB"] = "0"
        
        mock_client = MagicMock(spec=GroqLLMClient)
        # Attempt 1 returns invalid json, Attempt 2 returns valid json
        mock_client.generate_completion.side_effect = [
            ("INVALID JSON CONTENT", {"duration_sec": 0.1}),
            (
                json.dumps({
                    "category": "bug",
                    "urgency": "normal",
                    "confidence": 0.85,
                    "reason": "Repaired JSON response."
                }),
                {"duration_sec": 0.1}
            )
        ]

        res = run_triage("The login button doesn't work.", client=mock_client)
        self.assertEqual(res.category, CategoryEnum.BUG)
        self.assertEqual(res.reason, "Repaired JSON response.")
        self.assertEqual(mock_client.generate_completion.call_count, 2)

    def test_08_successful_repair_flow(self):
        os.environ["LLM_STUB"] = "0"

        mock_client = MagicMock(spec=GroqLLMClient)
        # Attempt 1 returns invalid enum, Attempt 2 returns valid schema
        invalid_schema_json = json.dumps({
            "category": "INVALID_CATEGORY_NAME",
            "urgency": "normal",
            "confidence": 0.9,
            "reason": "Invalid enum category"
        })
        valid_schema_json = json.dumps({
            "category": "billing",
            "urgency": "high",
            "confidence": 0.95,
            "reason": "Valid category after repair"
        })

        mock_client.generate_completion.side_effect = [
            (invalid_schema_json, {"duration_sec": 0.1}),
            (valid_schema_json, {"duration_sec": 0.1})
        ]

        res = run_triage("I need a refund for double charge", client=mock_client)
        self.assertEqual(res.category, CategoryEnum.BILLING)
        self.assertEqual(res.urgency, UrgencyEnum.HIGH)
        self.assertEqual(mock_client.generate_completion.call_count, 2)

    def test_09_failed_repair_logs_quarantine_and_returns_422(self):
        os.environ["LLM_STUB"] = "0"

        mock_client = MagicMock(spec=GroqLLMClient)
        # Both Attempt 1 and Repair Attempt return invalid json
        mock_client.generate_completion.side_effect = [
            ("STILL_BAD_1", {"duration_sec": 0.1}),
            ("STILL_BAD_2", {"duration_sec": 0.1})
        ]

        with patch("llm.service.GroqLLMClient", return_value=mock_client):
            res = client.post("/triage", json={"text": "Something broke"})
            self.assertEqual(res.status_code, 422)

        # Check quarantine file exists and contains entries
        self.assertTrue(os.path.exists(QUARANTINE_PATH))
        with open(QUARANTINE_PATH, "r", encoding="utf-8") as f:
            lines = f.readlines()
            self.assertGreater(len(lines), 0)

    def test_10_llm_enabled_false_kill_switch(self):
        os.environ["LLM_ENABLED"] = "false"
        res = client.post("/triage", json={"text": "I was charged twice!"})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["category"], "other")
        self.assertEqual(data["urgency"], "normal")
        self.assertEqual(data["confidence"], 0.0)
        self.assertEqual(data["reason"], "LLM classification is disabled.")

    def test_11_llm_timeout_returns_504(self):
        os.environ["LLM_STUB"] = "0"

        mock_client = MagicMock(spec=GroqLLMClient)
        mock_client.generate_completion.side_effect = APITimeoutError(request=MagicMock())

        with patch("llm.service.GroqLLMClient", return_value=mock_client):
            res = client.post("/triage", json={"text": "Test timeout message"})
            self.assertEqual(res.status_code, 504)

    def test_12_http_429_transient_retry(self):
        os.environ["LLM_STUB"] = "0"
        
        # Test client-level retry for 429
        llm_client = GroqLLMClient(max_retries=1)
        mock_chat = MagicMock()
        
        mock_resp = MagicMock()
        mock_resp.choices = [MagicMock(message=MagicMock(content=json.dumps({
            "category": "billing",
            "urgency": "normal",
            "confidence": 0.9,
            "reason": "Recovered after 429 retry"
        })))]
        mock_resp.usage = MagicMock(prompt_tokens=10, completion_tokens=10, total_tokens=20)

        mock_chat.completions.create.side_effect = [
            RateLimitError(message="Rate limit", response=make_mock_error_resp(429), body=None),
            mock_resp
        ]
        llm_client._client = MagicMock(chat=mock_chat)

        content, meta = llm_client.generate_completion("sys", "user")
        self.assertIn("billing", content)
        self.assertEqual(mock_chat.completions.create.call_count, 2)

    def test_13_http_5xx_transient_retry(self):
        os.environ["LLM_STUB"] = "0"

        llm_client = GroqLLMClient(max_retries=1)
        mock_chat = MagicMock()
        
        mock_resp = MagicMock()
        mock_resp.choices = [MagicMock(message=MagicMock(content=json.dumps({
            "category": "bug",
            "urgency": "high",
            "confidence": 0.95,
            "reason": "Recovered after 500 retry"
        })))]
        mock_resp.usage = MagicMock(prompt_tokens=10, completion_tokens=10, total_tokens=20)

        mock_chat.completions.create.side_effect = [
            InternalServerError(message="Internal error", response=make_mock_error_resp(500), body=None),
            mock_resp
        ]
        llm_client._client = MagicMock(chat=mock_chat)

        content, meta = llm_client.generate_completion("sys", "user")
        self.assertIn("bug", content)
        self.assertEqual(mock_chat.completions.create.call_count, 2)

    def test_14_http_401_no_retry(self):
        os.environ["LLM_STUB"] = "0"

        llm_client = GroqLLMClient(max_retries=2)
        mock_chat = MagicMock()
        mock_chat.completions.create.side_effect = AuthenticationError(message="Invalid API Key", response=make_mock_error_resp(401), body=None)
        llm_client._client = MagicMock(chat=mock_chat)

        with self.assertRaises(AuthenticationError):
            llm_client.generate_completion("sys", "user")

        # Must fail immediately on attempt 1 without retrying
        self.assertEqual(mock_chat.completions.create.call_count, 1)

    def test_15_http_403_no_retry(self):
        os.environ["LLM_STUB"] = "0"

        llm_client = GroqLLMClient(max_retries=2)
        mock_chat = MagicMock()
        mock_chat.completions.create.side_effect = PermissionDeniedError(message="Forbidden", response=make_mock_error_resp(403), body=None)
        llm_client._client = MagicMock(chat=mock_chat)

        with self.assertRaises(PermissionDeniedError):
            llm_client.generate_completion("sys", "user")

        # Must fail immediately on attempt 1 without retrying
        self.assertEqual(mock_chat.completions.create.call_count, 1)


    def test_16_existing_endpoints_regression_check(self):
        res_health = client.get("/health")
        self.assertEqual(res_health.status_code, 200)

        res_public = client.get("/public/info")
        self.assertEqual(res_public.status_code, 200)

        res_ai = client.post("/ai/generate", json={"prompt": "Explain FastAPI"})
        self.assertEqual(res_ai.status_code, 202)
        self.assertIn("job_id", res_ai.json())


if __name__ == "__main__":
    unittest.main()
