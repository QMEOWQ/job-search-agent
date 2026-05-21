import type { HistoryRound, Job, JobRun, JobRunRequest, Platform } from "../types";

async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
    ...options,
  });

  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export async function fetchPlatforms(): Promise<{
  platforms: Platform[];
  regular_random_keys: string[];
}> {
  return requestJson("/api/platforms");
}

export async function createRun(payload: JobRunRequest): Promise<JobRun> {
  return requestJson("/api/jobs/runs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchRun(runId: string): Promise<JobRun> {
  return requestJson(`/api/jobs/runs/${runId}`);
}

export async function fetchRunJobs(runId: string): Promise<Job[]> {
  return requestJson(`/api/jobs/runs/${runId}/jobs`);
}

export async function fetchHistory(): Promise<{ rounds: HistoryRound[] }> {
  return requestJson("/api/jobs/history");
}

export function csvExportUrl(): string {
  return "/api/jobs/export/csv";
}
