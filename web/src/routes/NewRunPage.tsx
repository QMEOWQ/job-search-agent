import { FormEvent, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { createRun, fetchPlatforms } from "../api/client";
import type { Platform } from "../types";

type Mode = "random" | "specific";

export default function NewRunPage() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<Mode>("random");
  const [platforms, setPlatforms] = useState<Platform[]>([]);
  const [regularKeys, setRegularKeys] = useState<string[]>([]);
  const [selectedPlatforms, setSelectedPlatforms] = useState<Record<string, number>>({
    boss: 5,
    zhilian: 5,
  });
  const [multiCount, setMultiCount] = useState(3);
  const [jobsPerSite, setJobsPerSite] = useState(5);
  const [targetCount, setTargetCount] = useState(20);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchPlatforms()
      .then((data) => {
        setPlatforms(data.platforms);
        setRegularKeys(data.regular_random_keys);
      })
      .catch((reason: Error) => setError(reason.message));
  }, []);

  const regularPlatforms = useMemo(
    () => platforms.filter((platform) => regularKeys.includes(platform.key)),
    [platforms, regularKeys],
  );

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSubmitting(true);
    setError("");
    try {
      const run = await createRun(
        mode === "random"
          ? {
              target_count: targetCount,
              multi_count: multiCount,
              jobs_per_site: jobsPerSite,
              platform_quotas: null,
            }
          : {
              target_count: Object.values(selectedPlatforms).reduce(
                (sum, quota) => sum + quota,
                0,
              ),
              multi_count: null,
              jobs_per_site: jobsPerSite,
              platform_quotas: selectedPlatforms,
            },
      );
      navigate(`/runs/${run.run_id}`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "任务启动失败");
    } finally {
      setIsSubmitting(false);
    }
  }

  function togglePlatform(platformKey: string) {
    setSelectedPlatforms((current) => {
      const next = { ...current };
      if (next[platformKey]) {
        delete next[platformKey];
      } else {
        next[platformKey] = jobsPerSite;
      }
      return next;
    });
  }

  return (
    <section className="hero-grid">
      <div className="hero-copy">
        <p className="eyebrow">Smart job search</p>
        <h2>少刷一点页面，多看一点机会。</h2>
        <p>
          选择想关注的平台和数量，系统会自动整理 AI 方向校招岗位、提取技能要求，并跳过已经看过的重复机会。
        </p>
        <div className="metric-row">
          <div>
            <strong>{regularPlatforms.length}</strong>
            <span>常规平台</span>
          </div>
          <div>
            <strong>{targetCount}</strong>
            <span>目标岗位</span>
          </div>
          <div>
            <strong>{jobsPerSite}</strong>
            <span>单站配额</span>
          </div>
        </div>
      </div>

      <form className="panel run-form" onSubmit={handleSubmit}>
        <div className="segmented">
          <button type="button" className={mode === "random" ? "active" : ""} onClick={() => setMode("random")}>
            随机平台
          </button>
          <button type="button" className={mode === "specific" ? "active" : ""} onClick={() => setMode("specific")}>
            指定平台
          </button>
        </div>

        {mode === "random" ? (
          <div className="form-grid">
            <label>
              随机平台数
              <input value={multiCount} type="number" min={1} max={9} onChange={(event) => setMultiCount(Number(event.target.value))} />
            </label>
            <label>
              每站每轮条数
              <input value={jobsPerSite} type="number" min={1} max={50} onChange={(event) => setJobsPerSite(Number(event.target.value))} />
            </label>
            <label>
              总目标数
              <input value={targetCount} type="number" min={1} max={200} onChange={(event) => setTargetCount(Number(event.target.value))} />
            </label>
          </div>
        ) : (
          <>
            <div className="platform-picker">
              {regularPlatforms.map((platform) => (
                <button
                  key={platform.key}
                  type="button"
                  className={selectedPlatforms[platform.key] ? "chip selected" : "chip"}
                  onClick={() => togglePlatform(platform.key)}
                >
                  {platform.name}
                </button>
              ))}
            </div>
            <div className="quota-list">
              {Object.entries(selectedPlatforms).map(([platformKey, quota]) => {
                const platformName =
                  platforms.find((platform) => platform.key === platformKey)?.name ??
                  platformKey;
                return (
                  <label key={platformKey}>
                    {platformName} 配额
                    <input
                      value={quota}
                      type="number"
                      min={1}
                      max={50}
                      onChange={(event) =>
                        setSelectedPlatforms((current) => ({
                          ...current,
                          [platformKey]: Number(event.target.value),
                        }))
                      }
                    />
                  </label>
                );
              })}
            </div>
          </>
        )}

        {error && <p className="error">{error}</p>}
        <button className="primary-button" type="submit" disabled={isSubmitting}>
          {isSubmitting ? "启动中..." : "启动采集任务"}
        </button>
      </form>
    </section>
  );
}
