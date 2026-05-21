type LogPanelProps = {
  logs: string[];
};

export default function LogPanel({ logs }: LogPanelProps) {
  return (
    <section className="panel log-panel">
      <div className="panel-title">
        <h2>运行轨迹</h2>
        <span>{logs.length} 条事件</span>
      </div>
      <div className="logs">
        {logs.length === 0 ? (
          <p className="muted">等待后端任务开始...</p>
        ) : (
          logs.map((log, index) => <code key={`${log}-${index}`}>{log}</code>)
        )}
      </div>
    </section>
  );
}
