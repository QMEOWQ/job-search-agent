from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


REQUIRED_JOB_FIELDS = (
    "title",
    "company",
    "location",
    "salary",
    "benefits",
    "tech_tags",
    "requirements",
    "source",
    "job_url",
)


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str
    source: str
    backend: str


@dataclass
class JobPosting:
    title: str
    company: str
    location: str
    salary: str
    benefits: str
    tech_tags: list[str]
    requirements: str
    source: str
    job_url: str
    confidence: float = 0.0
    evidence: str = ""
    raw_query: str = ""

    def key(self) -> str:
        normalized_company = "".join(self.company.lower().split())
        normalized_title = "".join(self.title.lower().split())
        normalized_url = self.job_url.split("?")[0].rstrip("/")
        return f"{normalized_company}|{normalized_title}|{normalized_url}"

    def public_dict(self) -> dict[str, Any]:
        data = asdict(self)
        public_data = {field_name: data[field_name] for field_name in REQUIRED_JOB_FIELDS}
        public_data["tech_tags"] = ",".join(self.tech_tags)
        return public_data


@dataclass
class AgentState:
    goal: str
    iteration: int = 0
    accepted_jobs: dict[str, JobPosting] = field(default_factory=dict)
    rejected_count: int = 0
    used_queries: set[str] = field(default_factory=set)
    failed_backends: set[str] = field(default_factory=set)

    @property
    def job_count(self) -> int:
        return len(self.accepted_jobs)

    def add_jobs(self, jobs: list[JobPosting]) -> int:
        added_count = 0
        for job in jobs:
            job_key = job.key()
            if job_key not in self.accepted_jobs:
                self.accepted_jobs[job_key] = job
                added_count += 1
        return added_count

