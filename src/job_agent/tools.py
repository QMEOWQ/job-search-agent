from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

from job_agent.config import AppConfig
from job_agent.models import SearchResult


REQUEST_TIMEOUT_SECONDS = 20
DEFAULT_USER_AGENT = "inspire-ai-job-agent/0.1"


class SearchBackend(Protocol):
    name: str

    def search(self, query: str, count: int) -> list[SearchResult]:
        raise NotImplementedError


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: dict[str, Any]


def _request_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
) -> HttpResponse:
    encoded_payload = None
    request_headers = {"User-Agent": DEFAULT_USER_AGENT, **(headers or {})}
    if payload is not None:
        encoded_payload = json.dumps(payload).encode("utf-8")
        request_headers["Content-Type"] = "application/json"

    request = urllib.request.Request(
        url,
        data=encoded_payload,
        headers=request_headers,
        method=method,
    )

    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return HttpResponse(
                status=response.status,
                body=json.loads(response.read().decode("utf-8")),
            )
    except urllib.error.HTTPError as error:
        error_body = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {error.code}: {error_body}") from error


def _source_from_url(url: str) -> str:
    hostname = urllib.parse.urlparse(url).netloc.lower()
    if hostname.startswith("www."):
        hostname = hostname[4:]

    source_map = {
        "zhipin.com": "BOSS直聘",
        "zhaopin.com": "智联招聘",
        "51job.com": "前程无忧",
        "liepin.com": "猎聘",
        "lagou.com": "拉勾",
        "shixiseng.com": "实习僧",
        "yingjiesheng.com": "应届生求职网",
        "nowcoder.com": "牛客招聘",
        "maimai.cn": "脉脉高聘",
        "jobs.bytedance.com": "字节跳动招聘",
        "campus.alibaba.com": "阿里巴巴校招",
        "campus.tencent.com": "腾讯校招",
        "zhaopin.meituan.com": "美团招聘",
        "campus.jd.com": "京东校招",
        "talent.baidu.com": "百度校招",
        "career.huawei.com": "华为招聘",
    }
    for domain, source in source_map.items():
        if hostname.endswith(domain):
            return source
    return hostname or "unknown"


class BingSearchBackend:
    name = "bing"

    def __init__(self, api_key: str, endpoint: str) -> None:
        self.api_key = api_key
        self.endpoint = endpoint

    def search(self, query: str, count: int) -> list[SearchResult]:
        params = urllib.parse.urlencode(
            {
                "q": query,
                "count": count,
                "mkt": "zh-CN",
                "responseFilter": "Webpages",
                "safeSearch": "Moderate",
            }
        )
        response = _request_json(
            f"{self.endpoint}?{params}",
            headers={"Ocp-Apim-Subscription-Key": self.api_key},
        )
        values = response.body.get("webPages", {}).get("value", [])
        return [
            SearchResult(
                title=item.get("name", ""),
                url=item.get("url", ""),
                snippet=item.get("snippet", ""),
                source=_source_from_url(item.get("url", "")),
                backend=self.name,
            )
            for item in values
            if item.get("url")
        ]


class TavilySearchBackend:
    name = "tavily"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def search(self, query: str, count: int) -> list[SearchResult]:
        response = _request_json(
            "https://api.tavily.com/search",
            method="POST",
            payload={
                "api_key": self.api_key,
                "query": query,
                "search_depth": "basic",
                "max_results": count,
                "include_answer": False,
                "include_raw_content": False,
            },
        )
        return [
            SearchResult(
                title=item.get("title", ""),
                url=item.get("url", ""),
                snippet=item.get("content", ""),
                source=_source_from_url(item.get("url", "")),
                backend=self.name,
            )
            for item in response.body.get("results", [])
            if item.get("url")
        ]


class SerpApiSearchBackend:
    name = "serpapi"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def search(self, query: str, count: int) -> list[SearchResult]:
        params = urllib.parse.urlencode(
            {
                "engine": "google",
                "q": query,
                "api_key": self.api_key,
                "num": count,
                "hl": "zh-cn",
                "gl": "cn",
            }
        )
        response = _request_json(f"https://serpapi.com/search.json?{params}")
        return [
            SearchResult(
                title=item.get("title", ""),
                url=item.get("link", ""),
                snippet=item.get("snippet", ""),
                source=_source_from_url(item.get("link", "")),
                backend=self.name,
            )
            for item in response.body.get("organic_results", [])
            if item.get("link")
        ]


def build_search_backends(config: AppConfig) -> list[SearchBackend]:
    backends: list[SearchBackend] = []
    for backend_name in config.search_backends:
        normalized_backend_name = backend_name.lower()
        if normalized_backend_name == "bing" and config.bing_search_api_key:
            backends.append(
                BingSearchBackend(
                    api_key=config.bing_search_api_key,
                    endpoint=config.bing_search_endpoint,
                )
            )
        elif normalized_backend_name == "tavily" and config.tavily_api_key:
            backends.append(TavilySearchBackend(api_key=config.tavily_api_key))
        elif normalized_backend_name == "serpapi" and config.serpapi_api_key:
            backends.append(SerpApiSearchBackend(api_key=config.serpapi_api_key))

    if not backends:
        raise ValueError(
            "No search backend is configured. Set BING_SEARCH_API_KEY, "
            "TAVILY_API_KEY, or SERPAPI_API_KEY."
        )
    return backends

