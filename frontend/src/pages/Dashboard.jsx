import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Database, History, Search, Server } from "lucide-react";
import PageHeader from "../components/PageHeader.jsx";
import StatCard from "../components/StatCard.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { Empty, ErrorNotice, Loading } from "../components/Feedback.jsx";
import { useHealth } from "../context/HealthContext.jsx";
import { useApi } from "../hooks/useApi.js";
import { api } from "../services/api.js";
import { timeAgo } from "../utils/format.js";

export default function Dashboard() {
  const health = useHealth();
  const dashboard = useApi(api.dashboard);
  const status = useApi(api.status);
  const [text, setText] = useState("");
  const navigate = useNavigate();

  const submit = (event) => {
    event.preventDefault();
    if (text.trim()) navigate(`/search?q=${encodeURIComponent(text.trim())}`);
  };
  const reloadAll = () => { health.reload(); dashboard.reload(); status.reload(); };

  const apiValue = health.loading ? "…" : health.error ? "Unreachable" : health.data.status === "healthy" ? "Healthy" : "Unhealthy";
  const dbValue = health.loading ? "…" : health.error ? "Unknown" : health.data.database === "connected" ? "Connected" : "Disconnected";

  return (
    <>
      <PageHeader title="Research Dashboard" subtitle="Application status and recent activity." />

      {health.error && <div className="mb-6"><ErrorNotice message={health.error} onRetry={reloadAll} /></div>}

      <form onSubmit={submit} className="mb-6 flex gap-2">
        <input className="input" value={text} onChange={(e) => setText(e.target.value)}
          placeholder="Enter a research question…" aria-label="Research question" maxLength={1000} />
        <button className="btn btn-primary" type="submit"><Search size={16} /> Search</button>
      </form>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard label="Backend API" value={apiValue} icon={Server} />
        <StatCard label="Database" value={dbValue} icon={Database} />
        <StatCard label="Saved queries" value={dashboard.data ? dashboard.data.query_count : "…"} icon={History} />
      </div>
      {health.data && (
        <p className="mt-2 text-xs text-muted">{health.data.application} · version {health.data.version}</p>
      )}

      <div className="mt-6 grid gap-4 md:grid-cols-2">
        <section className="card">
          <h2 className="label border-b border-line px-4 py-3">Recent queries</h2>
          {dashboard.loading && <div className="p-4"><Loading /></div>}
          {dashboard.error && !health.error && <div className="p-4"><ErrorNotice message={dashboard.error} onRetry={dashboard.reload} /></div>}
          {dashboard.data && dashboard.data.recent_queries.length === 0 && <Empty>No queries yet.</Empty>}
          {dashboard.data && dashboard.data.recent_queries.length > 0 && (
            <ul className="divide-y divide-line">
              {dashboard.data.recent_queries.map((q) => (
                <li key={q.id} className="flex items-baseline justify-between gap-4 px-4 py-3 text-sm">
                  <Link to={`/search?q=${encodeURIComponent(q.text)}`} className="truncate hover:underline">{q.text}</Link>
                  <span className="shrink-0 text-xs text-muted">{timeAgo(q.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="card">
          <h2 className="label border-b border-line px-4 py-3">Project roadmap</h2>
          {status.loading && <div className="p-4"><Loading /></div>}
          {status.error && !health.error && <div className="p-4"><ErrorNotice message={status.error} onRetry={status.reload} /></div>}
          {status.data && (
            <ul className="divide-y divide-line">
              {status.data.features.map((f) => (
                <li key={f.phase} className="flex items-center justify-between gap-4 px-4 py-2.5 text-sm">
                  <span><span className="mr-3 font-mono text-xs text-muted">P{f.phase}</span>{f.name}</span>
                  <StatusBadge status={f.status} />
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </>
  );
}
