from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


DEFAULT_MODEL_NAME = "gpt-4o-mini"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_TARGET_JOB_COUNT = 50
DEFAULT_MAX_ITERATIONS = 8
DEFAULT_RESULTS_PER_QUERY = 10
DEFAULT_OUTPUT_DIR = "output"


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _read_bool(name: str, default: bool = False) -> bool:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    return raw_value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _read_int(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None or raw_value.strip() == "":
        return default
    return int(raw_value)


@dataclass(frozen=True)
class AppConfig:
    openai_api_key: str
    openai_base_url: str
    model_name: str
    search_backends: list[str]
    bing_search_api_key: str | None
    bing_search_endpoint: str
    tavily_api_key: str | None
    serpapi_api_key: str | None
    target_job_count: int
    max_iterations: int
    results_per_query: int
    output_dir: Path
    llm_web_search_enabled: bool

    @classmethod
    def from_env(cls) -> "AppConfig":
        load_dotenv()

        openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not openai_api_key:
            raise ValueError("OPENAI_API_KEY is required for the LLM-driven agent.")

        search_backends = _split_csv(os.getenv("SEARCH_BACKENDS", "bing,tavily,serpapi"))
        if not search_backends:
            raise ValueError("SEARCH_BACKENDS must contain at least one backend name.")

        return cls(
            openai_api_key=openai_api_key,
            openai_base_url=os.getenv("OPENAI_BASE_URL", DEFAULT_OPENAI_BASE_URL).strip(),
            model_name=os.getenv("MODEL_NAME", DEFAULT_MODEL_NAME).strip(),
            search_backends=search_backends,
            bing_search_api_key=os.getenv("BING_SEARCH_API_KEY"),
            bing_search_endpoint=os.getenv(
                "BING_SEARCH_ENDPOINT",
                "https://api.bing.microsoft.com/v7.0/search",
            ).strip(),
            tavily_api_key=os.getenv("TAVILY_API_KEY"),
            serpapi_api_key=os.getenv("SERPAPI_API_KEY"),
            target_job_count=_read_int("TARGET_JOB_COUNT", DEFAULT_TARGET_JOB_COUNT),
            max_iterations=_read_int("MAX_ITERATIONS", DEFAULT_MAX_ITERATIONS),
            results_per_query=_read_int("RESULTS_PER_QUERY", DEFAULT_RESULTS_PER_QUERY),
            output_dir=Path(os.getenv("OUTPUT_DIR", DEFAULT_OUTPUT_DIR)),
            llm_web_search_enabled=_read_bool("LLM_WEB_SEARCH_ENABLED", False),
        )

