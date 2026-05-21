import { NavLink, Outlet } from "react-router-dom";

export default function App() {
  return (
    <div className="shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Campus AI Engineer Search</p>
          <h1>Inspire Job Agent</h1>
        </div>
        <nav className="nav">
          <NavLink to="/">新任务</NavLink>
          <NavLink to="/history">历史结果</NavLink>
          <a href="/api/jobs/export/csv">CSV 导出</a>
        </nav>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  );
}
