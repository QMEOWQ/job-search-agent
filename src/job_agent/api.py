from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from job_agent.config import AppConfig
from job_agent.output import load_history
from job_agent.platforms import REGULAR_RANDOM_PLATFORM_KEYS
from job_agent.run_store import RunStore
from job_agent.service import DEFAULT_JOBS_PER_SITE, JobRunRequest, list_platforms


app = FastAPI(title="Inspire AI Job Agent API")
run_store = RunStore(max_workers=1)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class JobRunCreateRequest(BaseModel):
    target_count: int = Field(default=50, ge=1, le=200)
    multi_count: Optional[int] = Field(default=3, ge=1, le=9)
    jobs_per_site: int = Field(default=DEFAULT_JOBS_PER_SITE, ge=1, le=50)
    platform_quotas: Optional[Dict[str, int]] = None
    output_dir: Optional[str] = None

    def to_service_request(self) -> JobRunRequest:
        return JobRunRequest(
            target_count=self.target_count,
            multi_count=None if self.platform_quotas else self.multi_count,
            jobs_per_site=self.jobs_per_site,
            platform_quotas=self.platform_quotas,
            output_dir=Path(self.output_dir) if self.output_dir else None,
        )


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/platforms")
def platforms() -> dict[str, Any]:
    return {
        "platforms": list_platforms(),
        "regular_random_keys": list(REGULAR_RANDOM_PLATFORM_KEYS),
    }


@app.post("/api/jobs/runs")
def create_job_run(request: JobRunCreateRequest) -> dict[str, object]:
    run_record = run_store.submit(request.to_service_request())
    return run_record.to_dict()


@app.get("/api/jobs/runs")
def list_job_runs() -> list[dict[str, object]]:
    return [run_record.to_dict() for run_record in run_store.list_runs()]


@app.get("/api/jobs/runs/{run_id}")
def get_job_run(run_id: str) -> dict[str, object]:
    run_record = run_store.get(run_id)
    if run_record is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    return run_record.to_dict()


@app.get("/api/jobs/runs/{run_id}/jobs")
def get_job_run_jobs(run_id: str) -> list[dict[str, object]]:
    run_record = run_store.get(run_id)
    if run_record is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    return [job.public_dict() for job in run_record.jobs]


@app.get("/api/jobs/history")
def get_job_history() -> dict[str, object]:
    config = AppConfig.from_env()
    return {"rounds": load_history(config.output_dir)}


@app.get("/api/jobs/export/csv")
def export_jobs_csv() -> FileResponse:
    config = AppConfig.from_env()
    csv_path = config.output_dir / "jobs.csv"
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="CSV output does not exist.")
    return FileResponse(
        path=csv_path,
        media_type="text/csv",
        filename="jobs.csv",
    )

