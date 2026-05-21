import type { Job } from "../types";

type JobCardProps = {
  job: Job;
};

export default function JobCard({ job }: JobCardProps) {
  const tags = job.tech_tags
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean);

  return (
    <article className="job-card">
      <div className="job-card__head">
        <div>
          <p className="source">{job.source}</p>
          <h3>{job.title}</h3>
          <p className="muted">
            {job.company} · {job.location || "未披露"}
          </p>
        </div>
        <span className="salary">{job.salary || "未披露"}</span>
      </div>
      <p className="requirements">{job.requirements}</p>
      <div className="tags">
        {tags.slice(0, 8).map((tag) => (
          <span key={tag}>{tag}</span>
        ))}
      </div>
      <a className="text-link" href={job.job_url} target="_blank" rel="noreferrer">
        查看岗位
      </a>
    </article>
  );
}
