"""
Background Job Worker Process
Continuously checks for pending AI jobs in the database/repository,
atomically updates status, executes AI completion, handles retries (up to 3 attempts),
and logs execution outcomes.
"""

import sys
import time
import signal
import logging
from repository import get_job_repository, JobRepository
from ai_service import process_ai_prompt
from report_service import generate_task_report

# Configure structured logging for background worker
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [Worker] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("background_worker")


def process_single_job(job: dict, job_repo: JobRepository) -> bool:
    """
    Processes a single pending background job.
    
    1. Idempotency Check & Atomic Claim:
       Attempts to mark job status from 'pending' -> 'processing'.
       If another process claimed it or job is completed, returns False immediately.
    2. Execution:
       - If prompt == 'REPORT_GENERATION': Calls generate_task_report(job_id) to query SQLite tasks.db and produce PDF.
       - Otherwise: Calls process_ai_prompt(prompt).
    3. State Transition:
       - On success: Saves result (text answer or PDF report path) and marks job 'completed'.
       - On exception: Increments retries count. If retries < 3, sets status back to 'pending'.
         After 3 failures, sets status to 'failed' and logs the error.
         
    :param job: Job dictionary record.
    :param job_repo: Active JobRepository instance.
    :return: True if job was processed successfully, False otherwise.
    """
    job_id = job["id"]
    attempt_num = job.get("retries", 0) + 1
    prompt = job.get("prompt", "")
    
    # 1. Atomic claim (pending -> processing)
    claimed = job_repo.mark_job_processing(job_id)
    if not claimed:
        logger.info(f"Job {job_id} is already being processed or not in pending state. Skipping.")
        return False

    logger.info(f"Processing job '{job_id}' (Attempt {attempt_num}/3) | Prompt/Type: '{prompt}'")
    
    try:
        # 2. Execute job processing function based on job type
        if prompt == "REPORT_GENERATION":
            logger.info(f"Generating task PDF report for job '{job_id}' from SQLite tasks.db...")
            result_text = generate_task_report(job_id)
        else:
            result_text = process_ai_prompt(prompt)
        
        # 3. Mark job as completed (idempotent: only updates if status is 'processing')
        completed = job_repo.mark_job_completed(job_id, result_text)
        if completed:
            logger.info(f"Job '{job_id}' successfully completed.")
            return True
        else:
            logger.warning(f"Job '{job_id}' could not be marked completed (state changed during execution).")
            return False

    except Exception as exc:
        err_msg = str(exc)
        logger.error(f"Error processing job '{job_id}' on attempt {attempt_num}: {err_msg}")
        
        # 4. Handle failure and retries
        updated_job = job_repo.mark_job_failed_or_retry(job_id, err_msg, max_retries=3)
        retries_count = updated_job.get("retries", 0)
        new_status = updated_job.get("status", "unknown")
        
        if new_status == "pending":
            logger.info(f"Job '{job_id}' requeued for retry (Retries: {retries_count}/3).")
        else:
            logger.error(f"Job '{job_id}' marked as FAILED after {retries_count} attempts.")
        return False


def run_worker(poll_interval: float = 1.0, run_once: bool = False) -> None:
    """
    Main background worker loop.
    Continuously polls the repository for pending jobs.
    
    :param poll_interval: Polling sleep interval in seconds.
    :param run_once: If True, exits loop after processing available pending jobs (useful for testing).
    """
    job_repo = get_job_repository()
    logger.info("Background job worker initialized and polling for pending jobs...")
    
    running = True

    def signal_handler(signum, frame):
        nonlocal running
        logger.info("Shutdown signal received. Stopping worker...")
        running = False

    # Attach signal listeners for graceful termination
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    while running:
        try:
            job = job_repo.fetch_next_pending_job()
            if job:
                process_single_job(job, job_repo)
            else:
                if run_once:
                    break
                time.sleep(poll_interval)
        except Exception as e:
            logger.error(f"Unexpected worker loop exception: {str(e)}")
            if run_once:
                break
            time.sleep(poll_interval)


if __name__ == "__main__":
    run_once_flag = "--once" in sys.argv
    run_worker(poll_interval=1.0, run_once=run_once_flag)
