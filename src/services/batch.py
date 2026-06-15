import threading
import uuid
from concurrent.futures import ThreadPoolExecutor


class BatchManager:
    def __init__(self, processor):
        self._processor = processor
        self._executor = ThreadPoolExecutor(max_workers=4)
        self._jobs = {}
        self._lock = threading.Lock()

    def start_job(self, payloads: list[dict]) -> str:
        job_id = uuid.uuid4().hex[:12]
        job = {
            "job_id": job_id,
            "status": "running",
            "total": len(payloads),
            "processed": 0,
            "passed": 0,
            "review_needed": 0,
            "failed": 0,
            "results": [],
            "errors": [],
        }
        with self._lock:
            self._jobs[job_id] = job

        self._executor.submit(self._run_job, job_id, payloads)
        return job_id

    def get_job(self, job_id: str):
        with self._lock:
            return self._jobs.get(job_id)

    def _run_job(self, job_id: str, payloads: list[dict]) -> None:
        for payload in payloads:
            try:
                result = self._processor(payload)
                self._store_result(job_id, result)
            except Exception as exc:  # pragma: no cover - defensive path
                self._store_error(job_id, payload["filename"], str(exc))

        with self._lock:
            if job_id in self._jobs:
                self._jobs[job_id]["status"] = "complete"

    def _store_result(self, job_id: str, result: dict) -> None:
        with self._lock:
            job = self._jobs[job_id]
            job["results"].append(result)
            job["processed"] += 1
            summary = result["summary_status"]
            if summary == "Match":
                job["passed"] += 1
            elif summary == "Review Needed":
                job["review_needed"] += 1
            else:
                job["failed"] += 1

    def _store_error(self, job_id: str, filename: str, message: str) -> None:
        with self._lock:
            job = self._jobs[job_id]
            job["errors"].append({"filename": filename, "message": message})
            job["processed"] += 1
            job["failed"] += 1
