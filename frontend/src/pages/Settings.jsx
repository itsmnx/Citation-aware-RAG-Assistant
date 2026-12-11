import { Check, Minus } from "lucide-react";
import PageHeader from "../components/PageHeader.jsx";
import { ErrorNotice, Loading } from "../components/Feedback.jsx";
import { useTheme } from "../context/ThemeContext.jsx";
import { useApi } from "../hooks/useApi.js";
import { api } from "../services/api.js";

function KeyRow({ name, configured }) {
  return (
    <li className="flex items-center justify-between px-4 py-3 text-sm">
      <span className="font-mono text-xs">{name}</span>
      <span className={`flex items-center gap-1 text-xs ${configured ? "text-accent" : "text-muted"}`}>
        {configured ? <Check size={14} /> : <Minus size={14} />} {configured ? "Configured" : "Not set"}
      </span>
    </li>
  );
}

export default function Settings() {
  const { theme, setTheme } = useTheme();
  const status = useApi(api.status);

  return (
    <>
      <PageHeader title="Settings" />

      <section className="card mb-6 p-4">
        <h2 className="label">Theme</h2>
        <div className="mt-3 flex gap-2">
          {["dark", "light"].map((option) => (
            <button key={option} onClick={() => setTheme(option)} aria-pressed={theme === option}
              className={`btn capitalize ${theme === option ? "btn-primary" : ""}`}>{option}</button>
          ))}
        </div>
      </section>

      <section className="card">
        <h2 className="label border-b border-line px-4 py-3">Server configuration</h2>
        {status.loading && <div className="p-4"><Loading /></div>}
        {status.error && <div className="p-4"><ErrorNotice message={status.error} onRetry={status.reload} /></div>}
        {status.data && (
          <>
            <p className="px-4 pt-4 text-sm">
              Selected LLM provider: <span className="font-mono">{status.data.llm_provider}</span>
              <span className="text-muted"> (used from Phase 5)</span>
            </p>
            <p className="px-4 pb-2 pt-1 text-xs text-muted">
              Keys are set in <span className="font-mono">.env</span> at the project root and never sent to the browser. Only whether each one is present is shown here.
            </p>
            <ul className="divide-y divide-line border-t border-line">
              {Object.entries(status.data.credentials).map(([name, ok]) => (
                <KeyRow key={name} name={name} configured={ok} />
              ))}
            </ul>
          </>
        )}
      </section>
    </>
  );
}
