import { useEffect, useMemo, useState } from "react";
import { fetchHistory } from "../api/client";
import JobCard from "../components/JobCard";
import type { HistoryRound } from "../types";

export default function HistoryPage() {
  const [rounds, setRounds] = useState<HistoryRound[]>([]);
  const [selectedRound, setSelectedRound] = useState<number | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchHistory()
      .then((data) => {
        const nextRounds = [...data.rounds].reverse();
        setRounds(nextRounds);
        setSelectedRound(nextRounds[0]?.round ?? null);
      })
      .catch((reason: Error) => setError(reason.message));
  }, []);

  const currentRound = useMemo(
    () => rounds.find((round) => round.round === selectedRound),
    [rounds, selectedRound],
  );

  return (
    <section className="page-stack">
      <div className="panel history-head">
        <div>
          <p className="eyebrow">Archive</p>
          <h2>历史采集结果</h2>
          <p className="muted">按 round 查看已写入 `output/jobs.json` 的岗位。</p>
        </div>
        <select
          value={selectedRound ?? ""}
          onChange={(event) => setSelectedRound(Number(event.target.value))}
        >
          {rounds.map((round) => (
            <option key={round.round} value={round.round}>
              Round {round.round} · {round.jobs.length} jobs
            </option>
          ))}
        </select>
      </div>

      {error && <p className="error">{error}</p>}
      {currentRound && (
        <>
          <p className="muted">采集时间：{currentRound.timestamp}</p>
          <section className="results-grid">
            {currentRound.jobs.map((job) => (
              <JobCard key={`${job.company}-${job.title}-${job.job_url}`} job={job} />
            ))}
          </section>
        </>
      )}
    </section>
  );
}
