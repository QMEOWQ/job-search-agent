export type Platform = {
  key: string;
  name: string;
  site_filters: string[];
};

export type Job = {
  title: string;
  company: string;
  location: string;
  salary: string;
  benefits: string;
  tech_tags: string;
  requirements: string;
  source: string;
  job_url: string;
};

export type JobRunRequest = {
  target_count: number;
  multi_count?: number | null;
  jobs_per_site: number;
  platform_quotas?: Record<string, number> | null;
};

export type JobRun = {
  run_id: string;
  status: "queued" | "running" | "succeeded" | "failed";
  created_at: string;
  updated_at: string;
  logs: string[];
  job_count: number;
  sources: string[];
  json_path?: string | null;
  csv_path?: string | null;
  error?: string | null;
  request: JobRunRequest & { output_dir?: string | null };
};

export type HistoryRound = {
  round: number;
  timestamp: string;
  jobs: Job[];
};
