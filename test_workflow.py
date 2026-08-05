"""
Integration & Verification Test Script for Async AI Background Job Processing (A6)
Tests:
1. Submitting AI job (HTTP 202 Accepted)
2. Immediate GET /jobs/{job_id} status check ('pending')
3. Background Worker processing ('pending' -> 'processing' -> 'completed')
4. GET /jobs/{job_id} completed result verification
5. Idempotency protection (completed jobs are never re-processed)
6. Error retries and failure state (re-tries up to 3 attempts, then status='failed')
7. Compatibility with existing /tasks and /health endpoints
"""

import sys
import time
from fastapi.testclient import TestClient

from main import app
from repository import get_job_repository
from worker import run_worker

client = TestClient(app)

def run_tests():
    print("=" * 70)
    print("RUNNING ASYNC AI BACKGROUND JOB WORKFLOW TESTS")
    print("=" * 70)

    # 1. Health check
    res = client.get("/health")
    assert res.status_code == 200, f"Health check failed: {res.text}"
    print("[OK] 1. Health check passed.")

    # 2. Existing tasks endpoints check
    res = client.get("/tasks")
    assert res.status_code == 200, f"Tasks endpoint failed: {res.text}"
    print(f"[OK] 2. Existing /tasks endpoint working ({len(res.json())} tasks found).")

    # 3. Submit AI Generation Job
    prompt_text = "What are the core benefits of FastAPI asynchronous background jobs?"
    submit_res = client.post("/ai/generate", json={"prompt": prompt_text})
    assert submit_res.status_code == 202, f"Expected 202 Accepted, got {submit_res.status_code}: {submit_res.text}"
    data = submit_res.json()
    assert "job_id" in data, "Response missing job_id"
    assert data["status"] == "pending", f"Expected status 'pending', got {data['status']}"
    job_id = data["job_id"]
    print(f"[OK] 3. POST /ai/generate returned 202 Accepted. Job ID: {job_id}")

    # 4. GET /jobs/{job_id} immediately
    status_res = client.get(f"/jobs/{job_id}")
    assert status_res.status_code == 200, f"Expected 200 OK, got {status_res.status_code}"
    status_data = status_res.json()
    assert status_data["job_id"] == job_id
    assert status_data["status"] == "pending"
    assert status_data["result"] is None
    assert status_data["retries"] == 0
    print(f"[OK] 4. GET /jobs/{job_id} initial state verified ('pending').")

    # 5. Process job using worker (run_once)
    print("[WORKER] Running background worker to process pending job...")
    run_worker(run_once=True)

    # 6. Verify completed job status
    status_res = client.get(f"/jobs/{job_id}")
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert status_data["status"] == "completed", f"Expected 'completed', got {status_data['status']}"
    assert status_data["result"] is not None and "AI Generated Response" in status_data["result"]
    assert status_data["error"] is None
    assert status_data["retries"] == 0
    print(f"[OK] 5. Worker processed job successfully. GET /jobs/{job_id} status: 'completed'")
    print(f"   Result snippet: {status_data['result'][:80]}...")

    # 7. Test Idempotency: Attempt to run worker again
    print("[IDEMPOTENCY] Testing Idempotency (ensuring completed job is not re-processed)...")
    run_worker(run_once=True)
    status_res_after = client.get(f"/jobs/{job_id}")
    assert status_res_after.json()["status"] == "completed"
    assert status_res_after.json()["result"] == status_data["result"]
    print("[OK] 6. Idempotency verified: Completed job remained unchanged.")

    # 8. Test Error Retries & Failed State
    print("[RETRIES] Testing Error Retry & Failure Handling...")
    fail_submit = client.post("/ai/generate", json={"prompt": "FAIL_TEST: Simulate service crash"})
    assert fail_submit.status_code == 202
    fail_job_id = fail_submit.json()["job_id"]

    # Run worker to process until retries exhaust
    run_worker(run_once=True)
    fail_res = client.get(f"/jobs/{fail_job_id}").json()
    assert fail_res["status"] == "failed", f"Expected 'failed' after 3 retries, got {fail_res['status']}"
    assert fail_res["retries"] == 3
    assert fail_res["error"] is not None and "Simulated AI completion service failure" in fail_res["error"]
    print(f"[OK] 7. Retries & failure state verified. Status: '{fail_res['status']}', Retries: {fail_res['retries']}/3, Error: '{fail_res['error']}'")

    # 9. Test A8 PDF Report Generation Job
    print("[REPORT] Testing A8 PDF Report Generation Job...")
    import os
    report_submit = client.post("/reports/generate")
    assert report_submit.status_code == 202, f"Expected 202 Accepted, got {report_submit.status_code}: {report_submit.text}"
    report_data = report_submit.json()
    assert "job_id" in report_data, "Report response missing job_id"
    assert report_data["status"] == "pending", f"Expected 'pending', got {report_data['status']}"
    rep_job_id = report_data["job_id"]
    print(f"[OK] 9a. POST /reports/generate returned 202 Accepted. Report Job ID: {rep_job_id}")

    # Process report job with worker
    run_worker(run_once=True)

    # Verify report status & report_path
    rep_status_res = client.get(f"/jobs/{rep_job_id}")
    assert rep_status_res.status_code == 200, f"Expected 200 OK, got {rep_status_res.status_code}"
    rep_status_data = rep_status_res.json()
    assert rep_status_data["status"] == "completed", f"Expected 'completed', got {rep_status_data['status']}"
    assert "report_path" in rep_status_data, "Completed report job missing 'report_path' field"
    expected_path = f"reports/report_{rep_job_id}.pdf"
    assert rep_status_data["report_path"] == expected_path, f"Expected '{expected_path}', got '{rep_status_data['report_path']}'"

    # Verify PDF file actually exists on disk
    full_pdf_disk_path = os.path.join(os.getcwd(), rep_status_data["report_path"])
    assert os.path.exists(full_pdf_disk_path), f"Generated PDF file not found at {full_pdf_disk_path}"
    assert os.path.getsize(full_pdf_disk_path) > 0, "Generated PDF file is empty"
    print(f"[OK] 9b. Report job completed successfully. Verified PDF file at: {expected_path}")

    # 10. Test Non-existent job
    res_404 = client.get("/jobs/non-existent-uuid-1234")
    assert res_404.status_code == 404
    assert res_404.json() == {"error": "Job not found"}
    print("[OK] 10. GET /jobs/non-existent returns 404 Not Found.")

    print("=" * 70)
    print("ALL TESTS PASSED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    run_tests()
