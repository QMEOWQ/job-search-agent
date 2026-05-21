from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

from job_agent.agent import JobSearchAgent
from job_agent.config import AppConfig
from job_agent.llm import LLMClient
from job_agent.models import JobPosting
from job_agent.output import load_existing_job_identity, write_outputs
from job_agent.platforms import PLATFORM_CATALOG, PlatformSpec, random_platform_specs
from job_agent.tools import build_search_backends


ProgressCallback = Callable[[str], None]
DEFAULT_JOBS_PER_SITE = 10


@dataclass(frozen=True)
class JobRunRequest:
    target_count: int = 50
    multi_count: int | None = None
    jobs_per_site: int = DEFAULT_JOBS_PER_SITE
    platform_quotas: dict[str, int] | None = None
    output_dir: Path | None = None


@dataclass(frozen=True)
class JobRunResult:
    jobs: list[JobPosting]
    json_path: Path
    csv_path: Path
    sources: list[str]


def run_job_search(
    request: JobRunRequest,
    *,
    progress_callback: ProgressCallback | None = None,
) -> JobRunResult:
    config = _build_config(request)
    existing_job_keys, existing_job_urls = load_existing_job_identity(config.output_dir)
    agent = JobSearchAgent(
        config=config,
        llm=LLMClient(config),
        search_backends=build_search_backends(config),
        existing_job_keys=existing_job_keys,
        existing_job_urls=existing_job_urls,
        progress_callback=progress_callback,
    )

    if request.platform_quotas:
        jobs = agent.run_with_platforms(_build_platform_specs(request.platform_quotas))
    elif request.multi_count is not None:
        jobs = run_random_multi_rounds(
            agent=agent,
            multi_count=request.multi_count,
            jobs_per_site=request.jobs_per_site,
            target_count=config.target_job_count,
            max_rounds=config.max_iterations,
            progress_callback=progress_callback,
        )
    else:
        jobs = agent.run()

    json_path, csv_path = write_outputs(jobs, config.output_dir)
    return JobRunResult(
        jobs=jobs,
        json_path=json_path,
        csv_path=csv_path,
        sources=sorted({job.source for job in jobs}),
    )


def run_random_multi_rounds(
    *,
    agent: JobSearchAgent,
    multi_count: int,
    jobs_per_site: int,
    target_count: int,
    max_rounds: int,
    progress_callback: ProgressCallback | None = None,
) -> list[JobPosting]:
    if multi_count <= 0:
        raise ValueError("multi_count must be a positive integer.")
    if jobs_per_site <= 0:
        raise ValueError("jobs_per_site must be a positive integer.")

    collected_jobs: list[JobPosting] = []
    seen_job_keys: set[str] = set()
    round_number = 0
    while len(collected_jobs) < target_count and round_number < max_rounds:
        round_number += 1
        platform_specs = random_platform_specs(multi_count, jobs_per_site)
        _emit(
            progress_callback,
            "[multi-round-start] "
            f"round={round_number} platforms="
            + ",".join(platform.key for platform in platform_specs),
        )

        round_new_count = 0
        for platform_spec in platform_specs:
            if len(collected_jobs) >= target_count:
                break

            platform_jobs = agent.run_with_platforms([platform_spec])
            for job in platform_jobs:
                job_key = job.key()
                if job_key in seen_job_keys:
                    continue
                collected_jobs.append(job)
                seen_job_keys.add(job_key)
                round_new_count += 1
                if len(collected_jobs) >= target_count:
                    break

        _emit(
            progress_callback,
            f"[multi-round-done] round={round_number} "
            f"new={round_new_count} total={len(collected_jobs)}/{target_count}",
        )

    return collected_jobs[:target_count]


def list_platforms() -> list[dict[str, object]]:
    return [
        {
            "key": platform_key,
            "name": platform_name,
            "site_filters": list(site_filters),
        }
        for platform_key, (platform_name, site_filters) in PLATFORM_CATALOG.items()
    ]


def _build_config(request: JobRunRequest) -> AppConfig:
    config = AppConfig.from_env()
    target_count = request.target_count
    if request.platform_quotas:
        target_count = sum(request.platform_quotas.values())

    config = replace(config, target_job_count=target_count)
    if request.output_dir is not None:
        config = replace(config, output_dir=request.output_dir)
    return config


def _build_platform_specs(platform_quotas: dict[str, int]) -> list[PlatformSpec]:
    platform_specs: list[PlatformSpec] = []
    for platform_key, quota in platform_quotas.items():
        normalized_key = platform_key.strip().lower()
        if normalized_key not in PLATFORM_CATALOG:
            raise ValueError(f"Unsupported platform: {platform_key}.")
        if quota <= 0:
            raise ValueError(f"Platform quota must be positive: {platform_key}.")

        platform_name, site_filters = PLATFORM_CATALOG[normalized_key]
        platform_specs.append(
            PlatformSpec(
                key=normalized_key,
                name=platform_name,
                quota=quota,
                site_filters=site_filters,
            )
        )
    return platform_specs


def _emit(progress_callback: ProgressCallback | None, message: str) -> None:
    if progress_callback is not None:
        progress_callback(message)
    else:
        print(message, flush=True)

