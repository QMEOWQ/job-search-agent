import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { createRun, csvExportUrl, fetchRun, fetchRunJobs } from "../api/client";
import JobCard from "../components/JobCard";
import LogPanel from "../components/LogPanel";
import type { Job, JobRun } from "../types";

const FINISHED_STATUSES = new Set(["succeeded", "failed"]);

export default function RunDetailPage() {
  const { runId } = useParams();
  const navigate = useNavigate();
  const [run, setRun] = useState<JobRun | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [error, setError] = useState("");
  const [isRetrying, setIsRetrying] = useState(false);

  useEffect(() => {
    if (!runId) {
      return;
    }

    let isMounted = true;
    const load = async () => {
      try {
        const nextRun = await fetchRun(runId);
        if (!isMounted) {
          return;
        }
        setRun(nextRun);
        if (nextRun.status === "succeeded") {
          setJobs(await fetchRunJobs(runId));
        }
      } catch (reason) {
        if (isMounted) {
          setError(reason instanceof Error ? reason.message : "读取任务失败");
        }
      }
    };

    load();
    const timer = window.setInterval(() => {
      if (!run || !FINISHED_STATUSES.has(run.status)) {
        load();
      }
    }, 2000);

    return () => {
      isMounted = false;
      window.clearInterval(timer);
    };
  }, [runId, run?.status]);

  const progressText = useMemo(() => {
    if (!run) {
      return "等待任务状态";
    }
    return `${run.job_count}/${run.request.target_count}`;
  }, [run]);

  async function handleRetryRun() {
    if (!run) {
      return;
    }

    setIsRetrying(true);
    setError("");
    try {
      const nextRun = await createRun({
        target_count: run.request.target_count,
        multi_count: run.request.platform_quotas ? null : run.request.multi_count,
        jobs_per_site: run.request.jobs_per_site,
        platform_quotas: run.request.platform_quotas ?? null,
      });
      navigate(`/runs/${nextRun.run_id}`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "重试任务启动失败");
    } finally {
      setIsRetrying(false);
    }
  }

  if (error) {
    return (
      <section className="panel error-panel">
        <p className="error">{error}</p>
        <button className="secondary-button" type="button" onClick={() => window.location.reload()}>
          重新连接
        </button>
      </section>
    );
  }

  return (
    <section className="page-stack">
      <div className="panel detail-hero">
        <div>
          <p className="eyebrow">Run detail</p>
          <h2>{run?.status ?? "loading"}</h2>
          <p className="muted">任务 ID：{runId}</p>
        </div>
        <div className="metric-row compact">
          <div>
            <strong>{progressText}</strong>
            <span>采集进度</span>
          </div>
          <div>
            <strong>{run?.sources.length ?? 0}</strong>
            <span>来源数</span>
          </div>
        </div>
        <div className="action-row">
          <button
            className="secondary-button"
            type="button"
            disabled={!run || isRetrying}
            onClick={handleRetryRun}
          >
            {isRetrying ? "重试中..." : "重试任务"}
          </button>
          <a className="secondary-button" href={csvExportUrl()}>
            下载 CSV
          </a>
          <Link className="secondary-button" to="/history">
            查看历史
          </Link>
        </div>
      </div>

      <LogPanel logs={run?.logs ?? []} />

      <section className="results-grid">
        {jobs.map((job) => (
          <JobCard key={`${job.company}-${job.title}-${job.job_url}`} job={job} />
        ))}
      </section>
    </section>
  );
}
