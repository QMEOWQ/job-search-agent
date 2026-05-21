from __future__ import annotations

import csv
import json
from pathlib import Path
from datetime import datetime

from job_agent.models import JobPosting, REQUIRED_JOB_FIELDS


def load_history(output_dir: Path) -> list[dict[str, object]]:
    return _read_existing_rounds(output_dir / "jobs.json")


def load_existing_job_identity(output_dir: Path) -> tuple[set[str], set[str]]:
    json_path = output_dir / "jobs.json"
    existing_keys: set[str] = set()
    existing_urls: set[str] = set()

    for round_item in _read_existing_rounds(json_path):
        jobs = round_item.get("jobs", [])
        if not isinstance(jobs, list):
            continue
        for raw_job in jobs:
            if not isinstance(raw_job, dict):
                continue
            job_key = build_job_key(
                title=str(raw_job.get("title", "")),
                company=str(raw_job.get("company", "")),
                job_url=str(raw_job.get("job_url", "")),
            )
            job_url = normalize_url(str(raw_job.get("job_url", "")))
            if job_key:
                existing_keys.add(job_key)
            if job_url:
                existing_urls.add(job_url)

    return existing_keys, existing_urls


def build_job_key(title: str, company: str, job_url: str) -> str:
    normalized_company = "".join(company.lower().split())
    normalized_title = "".join(title.lower().split())
    normalized_url = normalize_url(job_url)
    if not normalized_title and not normalized_company and not normalized_url:
        return ""
    return f"{normalized_company}|{normalized_title}|{normalized_url}"


def normalize_url(job_url: str) -> str:
    return job_url.split("?")[0].rstrip("/")


def write_outputs(jobs: list[JobPosting], output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)

    json_path = output_dir / "jobs.json"
    csv_path = output_dir / "jobs.csv"

    public_rows = [job.public_dict() for job in jobs]
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    existing_rounds = _read_existing_rounds(json_path)
    next_round = _next_round_number(existing_rounds)
    existing_rounds.append(
        {
            "round": next_round,
            "timestamp": timestamp,
            "jobs": public_rows,
        }
    )
    json_path.write_text(
        json.dumps({"rounds": existing_rounds}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    should_write_header = not csv_path.exists() or csv_path.stat().st_size == 0
    with csv_path.open("a", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=REQUIRED_JOB_FIELDS)
        if should_write_header:
            writer.writeheader()
        csv_file.write(f"\n# round {next_round} | {timestamp}\n")
        for row in public_rows:
            writer.writerow(row)

    return json_path, csv_path


def _read_existing_rounds(json_path: Path) -> list[dict[str, object]]:
    if not json_path.exists() or json_path.stat().st_size == 0:
        return []

    data = json.loads(json_path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("rounds"), list):
        return data["rounds"]
    if isinstance(data, list):
        return [{"round": 1, "timestamp": "", "jobs": data}]
    return []


def _next_round_number(rounds: list[dict[str, object]]) -> int:
    round_numbers = [
        int(round_item["round"])
        for round_item in rounds
        if isinstance(round_item.get("round"), int)
    ]
    if not round_numbers:
        return 1
    return max(round_numbers) + 1

