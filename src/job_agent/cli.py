from __future__ import annotations

import argparse
from pathlib import Path

from job_agent.platforms import (
    parse_multi_count,
    parse_multi_platforms,
)
from job_agent.service import DEFAULT_JOBS_PER_SITE, JobRunRequest, run_job_search


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="LLM-driven AI Engineer campus job search agent."
    )
    parser.add_argument(
        "--multi",
        help=(
            "Use a random platform count, for example: --multi 3. "
            "Legacy quotas still work: boss=20,zhilian=20."
        ),
    )
    parser.add_argument(
        "--jobs-per-site",
        type=int,
        default=DEFAULT_JOBS_PER_SITE,
        help="Jobs to collect from each selected platform in one round.",
    )
    parser.add_argument(
        "--target-count",
        type=int,
        help="Total jobs to collect. Random --multi keeps running rounds until this count.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Output directory. Defaults to OUTPUT_DIR or output.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    multi_count = parse_multi_count(args.multi)
    platform_specs = parse_multi_platforms(args.multi)
    platform_quotas = (
        {platform.key: platform.quota for platform in platform_specs}
        if platform_specs
        else None
    )
    request = JobRunRequest(
        target_count=args.target_count or 50,
        multi_count=multi_count,
        jobs_per_site=args.jobs_per_site,
        platform_quotas=platform_quotas,
        output_dir=args.output_dir,
    )
    result = run_job_search(request)

    print(f"saved_json={result.json_path}")
    print(f"saved_csv={result.csv_path}")
    print(f"job_count={len(result.jobs)}")
    if multi_count is not None:
        print(
            f"multi={multi_count} jobs_per_site={args.jobs_per_site} "
            f"target_count={request.target_count}"
        )
    elif platform_specs:
        print(
            "platforms="
            + ", ".join(f"{platform.name}:{platform.quota}" for platform in platform_specs)
        )
    print(f"sources={result.sources}")


if __name__ == "__main__":
    main()

