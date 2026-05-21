from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from uuid import uuid4

from job_agent.models import JobPosting
from job_agent.service import JobRunRequest, run_job_search


RUN_STATUS_QUEUED = "queued"
RUN_STATUS_RUNNING = "running"
RUN_STATUS_SUCCEEDED = "succeeded"
RUN_STATUS_FAILED = "failed"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@dataclass
class RunRecord:
    run_id: str
    request: JobRunRequest
    status: str = RUN_STATUS_QUEUED
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)
    logs: list[str] = field(default_factory=list)
    jobs: list[JobPosting] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    json_path: str | None = None
    csv_path: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "logs": self.logs[-200:],
            "job_count": len(self.jobs),
            "sources": self.sources,
            "json_path": self.json_path,
            "csv_path": self.csv_path,
            "error": self.error,
            "request": {
                "target_count": self.request.target_count,
                "multi_count": self.request.multi_count,
                "jobs_per_site": self.request.jobs_per_site,
                "platform_quotas": self.request.platform_quotas,
                "output_dir": str(self.request.output_dir)
                if self.request.output_dir is not None
                else None,
            },
        }


class RunStore:
    def __init__(self, max_workers: int = 1) -> None:
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._runs: dict[str, RunRecord] = {}
        self._futures: dict[str, Future[None]] = {}
        self._lock = Lock()

    def submit(self, request: JobRunRequest) -> RunRecord:
        run_id = uuid4().hex
        record = RunRecord(run_id=run_id, request=request)
        with self._lock:
            self._runs[run_id] = record
            self._futures[run_id] = self._executor.submit(self._execute, run_id)
        return record

    def get(self, run_id: str) -> RunRecord | None:
        with self._lock:
            return self._runs.get(run_id)

    def list_runs(self) -> list[RunRecord]:
        with self._lock:
            return sorted(
                self._runs.values(),
                key=lambda run_record: run_record.created_at,
                reverse=True,
            )

    def _execute(self, run_id: str) -> None:
        self._update(run_id, status=RUN_STATUS_RUNNING)
        try:
            record = self.get(run_id)
            if record is None:
                return

            result = run_job_search(
                record.request,
                progress_callback=lambda message: self.append_log(run_id, message),
            )
            self._update(
                run_id,
                status=RUN_STATUS_SUCCEEDED,
                jobs=result.jobs,
                sources=result.sources,
                json_path=str(result.json_path),
                csv_path=str(result.csv_path),
            )
        except Exception as error:
            self._update(run_id, status=RUN_STATUS_FAILED, error=str(error))
            self.append_log(run_id, f"[error] {error}")

    def append_log(self, run_id: str, message: str) -> None:
        with self._lock:
            record = self._runs.get(run_id)
            if record is None:
                return
            record.logs.append(f"{_now()} {message}")
            record.updated_at = _now()

    def _update(self, run_id: str, **updates: object) -> None:
        with self._lock:
            record = self._runs.get(run_id)
            if record is None:
                return
            for key, value in updates.items():
                setattr(record, key, value)
            record.updated_at = _now()

