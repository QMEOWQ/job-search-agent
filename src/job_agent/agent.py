from __future__ import annotations

import json
import random
import time
from dataclasses import asdict
from typing import Callable

from job_agent.config import AppConfig
from job_agent.llm import LLMClient
from job_agent.models import AgentState, JobPosting, SearchResult
from job_agent.output import build_job_key, normalize_url
from job_agent.platforms import PLATFORM_CATALOG, PlatformSpec
from job_agent.tools import SearchBackend


INITIAL_QUERY_COUNT = 8
FOLLOWUP_QUERY_COUNT = 6
MIN_CONFIDENCE = 0.72
MIN_SOURCE_COUNT = 2
MAX_RESULTS_PER_EXTRACTION = 40
MAX_EMPTY_PLATFORM_ITERATIONS = 2
ProgressCallback = Callable[[str], None]


PLANNER_SYSTEM_PROMPT = """You are an autonomous job-search planning agent.
Your job is to plan search queries for collecting AI Engineer campus or intern roles.
You must prefer real recruiting websites and official campus career pages.
You do not browse pages yourself. You only generate high-signal web-search queries.
Return only JSON."""


EXTRACTOR_SYSTEM_PROMPT = """You are an LLM information extraction and semantic filtering tool.
You receive search API results, not crawled web pages.
Accept only roles that are likely:
1. AI Engineer, ML Engineer, LLM Engineer, NLP, CV, recommendation, data intelligence, algorithm engineer, or similar.
2. Campus hiring, graduate hiring, internship, trainee, or new-grad oriented.

Reject generic backend/frontend/product roles unless the snippet clearly shows AI/ML/algorithm work.
For every accepted job, extract the required homework fields.
Use "未披露" for missing salary. Keep requirements short and skill-focused.
Return only JSON."""


def _compact_results(results: list[SearchResult]) -> list[dict[str, str]]:
    return [
        {
            "title": result.title,
            "url": result.url,
            "snippet": result.snippet,
            "source": result.source,
            "backend": result.backend,
        }
        for result in results
    ]


def _normalize_tags(raw_tags: object) -> list[str]:
    if isinstance(raw_tags, list):
        return [str(tag).strip() for tag in raw_tags if str(tag).strip()]
    if isinstance(raw_tags, str):
        return [tag.strip() for tag in raw_tags.split(",") if tag.strip()]
    return []


def _safe_float(value: object, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class JobSearchAgent:
    def __init__(
        self,
        config: AppConfig,
        llm: LLMClient,
        search_backends: list[SearchBackend],
        existing_job_keys: set[str] | None = None,
        existing_job_urls: set[str] | None = None,
        progress_callback: ProgressCallback | None = None,
    ) -> None:
        self.config = config
        self.llm = llm
        self.search_backends = search_backends
        self.existing_job_keys = existing_job_keys or set()
        self.existing_job_urls = existing_job_urls or set()
        self.progress_callback = progress_callback

    def run(self) -> list[JobPosting]:
        return self.run_with_platforms([])

    def run_with_platforms(self, platform_specs: list[PlatformSpec]) -> list[JobPosting]:
        if not platform_specs:
            return self._run_platform(
                PlatformSpec(
                    key="all",
                    name="多平台",
                    quota=self.config.target_job_count,
                    site_filters=tuple(
                        site_filter
                        for _, site_filters in PLATFORM_CATALOG.values()
                        for site_filter in site_filters
                    ),
                )
            )

        collected_jobs: list[JobPosting] = []
        seen_job_keys: set[str] = set()
        for platform_spec in platform_specs:
            platform_jobs = self._run_platform(platform_spec)
            for job in platform_jobs:
                job_key = job.key()
                if job_key not in seen_job_keys:
                    collected_jobs.append(job)
                    seen_job_keys.add(job_key)
        return collected_jobs

    def _run_platform(self, platform_spec: PlatformSpec) -> list[JobPosting]:
        self._emit(f"[platform-start] key={platform_spec.key} quota={platform_spec.quota}")
        state = AgentState(
            goal=(
                f"从 {platform_spec.name} 收集 {platform_spec.quota} 条 "
                "AI Engineer 校招/实习岗位，输出 JSON/CSV。"
            )
        )
        queries = self._plan_queries(state, INITIAL_QUERY_COUNT, platform_spec)
        empty_iteration_count = 0

        while (
            not self._platform_goal_reached(state, platform_spec)
            and state.iteration < self.config.max_iterations
        ):
            state.iteration += 1
            new_queries = [query for query in queries if query not in state.used_queries]
            if not new_queries:
                new_queries = self._plan_queries(
                    state,
                    FOLLOWUP_QUERY_COUNT,
                    platform_spec,
                )

            for query in new_queries:
                state.used_queries.add(query)

            self._emit(
                f"[search-start] platform={platform_spec.key} "
                f"iteration={state.iteration} queries={len(new_queries)}"
            )
            search_results = self._search(new_queries, state)
            self._emit(
                f"[extract-start] platform={platform_spec.key} "
                f"iteration={state.iteration} results={len(search_results)}"
            )
            extracted_jobs = self._extract_jobs(search_results, new_queries, platform_spec)
            added_count = state.add_jobs(extracted_jobs)
            state.rejected_count += max(len(search_results) - len(extracted_jobs), 0)
            if len(search_results) == 0 or added_count == 0:
                empty_iteration_count += 1
            else:
                empty_iteration_count = 0

            self._emit(
                f"[iteration-done] platform={platform_spec.key} iteration={state.iteration} "
                f"queries={len(new_queries)} "
                f"results={len(search_results)} accepted={len(extracted_jobs)} "
                f"new={added_count} total={state.job_count}/{platform_spec.quota}"
            )

            if self._platform_goal_reached(state, platform_spec):
                break
            if empty_iteration_count >= MAX_EMPTY_PLATFORM_ITERATIONS:
                self._emit(
                    f"[platform-stop] platform={platform_spec.key} "
                    f"reason=empty_iterations count={empty_iteration_count}"
                )
                break

            queries = self._plan_queries(state, FOLLOWUP_QUERY_COUNT, platform_spec)

        return list(state.accepted_jobs.values())[: platform_spec.quota]

    def _plan_queries(
        self,
        state: AgentState,
        query_count: int,
        platform_spec: PlatformSpec,
    ) -> list[str]:
        self._emit(
            f"[plan-start] platform={platform_spec.key} "
            f"iteration={state.iteration} need={platform_spec.quota - state.job_count}"
        )
        keyword_pool = [
            "AI Engineer 校招",
            "大模型算法工程师 校招",
            "机器学习工程师 实习",
            "NLP 算法工程师 校园招聘",
            "CV 算法工程师 实习生",
            "推荐算法工程师 应届生",
            "LLM Engineer intern",
            "数据智能 算法 校招",
            "算法工程师 26届",
            "人工智能工程师 应届生",
            "多模态算法 实习",
            "Agent 应用开发 校招",
        ]
        random.SystemRandom().shuffle(keyword_pool)
        planner_input = {
            "goal": state.goal,
            "target_platform": platform_spec.name,
            "platform_site_filters": list(platform_spec.site_filters),
            "target_job_count": platform_spec.quota,
            "current_job_count": state.job_count,
            "iteration": state.iteration,
            "search_nonce": f"{int(time.time())}-{random.SystemRandom().randint(1000, 9999)}",
            "used_queries": sorted(state.used_queries)[-30:],
            "accepted_sources": self._source_counts(state),
            "failed_backends": sorted(state.failed_backends),
            "query_count": query_count,
            "recommended_sites": list(platform_spec.site_filters),
            "keyword_pool": keyword_pool,
            "query_style_pool": [
                "combine one AI keyword with one campus keyword",
                "use one city keyword such as 北京 上海 深圳 杭州 广州 成都 南京",
                "use one graduation keyword such as 25届 26届 应届生 校园招聘 实习生",
                "avoid repeating the same opening keyword across rounds",
            ],
        }
        response = self.llm.complete_json(
            PLANNER_SYSTEM_PROMPT,
            "Generate the next search queries as JSON with shape "
            '{"queries":["..."],"reasoning":"short reason"}.\n'
            "Every query must include at least one platform_site_filter.\n"
            f"{json.dumps(planner_input, ensure_ascii=False)}",
        )
        raw_queries = response.get("queries", [])
        if not isinstance(raw_queries, list):
            return []
        queries = [
            self._ensure_platform_filter(str(query).strip(), platform_spec)
            for query in raw_queries
            if str(query).strip()
        ][:query_count]
        self._emit(f"[plan-done] platform={platform_spec.key} queries={len(queries)}")
        return queries

    def _search(self, queries: list[str], state: AgentState) -> list[SearchResult]:
        all_results: list[SearchResult] = []
        seen_urls: set[str] = set()
        for query in queries:
            for backend in self.search_backends:
                if backend.name in state.failed_backends:
                    continue
                try:
                    backend_results = backend.search(query, self.config.results_per_query)
                except Exception as error:
                    state.failed_backends.add(backend.name)
                    self._emit(f"[tool-fallback] {backend.name} failed: {error}")
                    continue

                for result in backend_results:
                    normalized_url = normalize_url(result.url)
                    if (
                        normalized_url
                        and normalized_url not in seen_urls
                        and normalized_url not in self.existing_job_urls
                    ):
                        seen_urls.add(normalized_url)
                        all_results.append(result)
        return all_results

    def _extract_jobs(
        self,
        search_results: list[SearchResult],
        queries: list[str],
        platform_spec: PlatformSpec,
    ) -> list[JobPosting]:
        if not search_results:
            return []

        accepted_jobs: list[JobPosting] = []
        for start_index in range(0, len(search_results), MAX_RESULTS_PER_EXTRACTION):
            batch = search_results[start_index : start_index + MAX_RESULTS_PER_EXTRACTION]
            response = self.llm.complete_json(
                EXTRACTOR_SYSTEM_PROMPT,
                "Extract matching jobs as JSON with shape "
                '{"jobs":[{"title":"","company":"","location":"","salary":"",'
                '"benefits":"","tech_tags":[],"requirements":"","source":"","job_url":"",'
                '"confidence":0.0,"evidence":""}],"rejected_count":0}.\n'
                f"Target platform: {platform_spec.name}\n"
                "Reject jobs whose source or URL does not match the target platform.\n"
                f"Search queries: {json.dumps(queries, ensure_ascii=False)}\n"
                f"Search results: {json.dumps(_compact_results(batch), ensure_ascii=False)}",
            )
            raw_jobs = response.get("jobs", [])
            if not isinstance(raw_jobs, list):
                continue
            accepted_jobs.extend(self._parse_jobs(raw_jobs, queries))
        return accepted_jobs

    def _parse_jobs(self, raw_jobs: list[object], queries: list[str]) -> list[JobPosting]:
        parsed_jobs: list[JobPosting] = []
        parsed_keys: set[str] = set()
        parsed_urls: set[str] = set()
        for raw_job in raw_jobs:
            if not isinstance(raw_job, dict):
                continue

            confidence = _safe_float(raw_job.get("confidence"))
            job_url = str(raw_job.get("job_url", "")).strip()
            title = str(raw_job.get("title", "")).strip()
            company = str(raw_job.get("company", "")).strip()
            if confidence < MIN_CONFIDENCE or not job_url or not title or not company:
                continue
            normalized_url = normalize_url(job_url)
            job_key = build_job_key(title=title, company=company, job_url=job_url)
            if (
                job_key in self.existing_job_keys
                or normalized_url in self.existing_job_urls
                or job_key in parsed_keys
                or normalized_url in parsed_urls
            ):
                continue

            job_posting = JobPosting(
                title=title,
                company=company,
                location=str(raw_job.get("location", "未披露")).strip() or "未披露",
                salary=str(raw_job.get("salary", "未披露")).strip() or "未披露",
                benefits=str(raw_job.get("benefits", "")).strip(),
                tech_tags=_normalize_tags(raw_job.get("tech_tags")),
                requirements=str(raw_job.get("requirements", "")).strip(),
                source=str(raw_job.get("source", "")).strip() or "unknown",
                job_url=job_url,
                confidence=confidence,
                evidence=str(raw_job.get("evidence", "")).strip(),
                raw_query=" | ".join(queries),
            )
            parsed_jobs.append(job_posting)
            parsed_keys.add(job_key)
            parsed_urls.add(normalized_url)
            self.existing_job_keys.add(job_key)
            self.existing_job_urls.add(normalized_url)
        return parsed_jobs

    def _source_counts(self, state: AgentState) -> dict[str, int]:
        source_counts: dict[str, int] = {}
        for job in state.accepted_jobs.values():
            source_counts[job.source] = source_counts.get(job.source, 0) + 1
        return source_counts

    def _platform_goal_reached(
        self,
        state: AgentState,
        platform_spec: PlatformSpec,
    ) -> bool:
        if state.job_count < platform_spec.quota:
            return False
        if platform_spec.key == "all":
            return len(self._source_counts(state)) >= MIN_SOURCE_COUNT
        return True

    def _ensure_platform_filter(self, query: str, platform_spec: PlatformSpec) -> str:
        if any(site_filter in query for site_filter in platform_spec.site_filters):
            return query
        return f"{query} {random.SystemRandom().choice(platform_spec.site_filters)}"

    def debug_state(self, jobs: list[JobPosting]) -> str:
        return json.dumps([asdict(job) for job in jobs], ensure_ascii=False, indent=2)

    def _emit(self, message: str) -> None:
        if self.progress_callback is not None:
            self.progress_callback(message)
        else:
            print(message, flush=True)

