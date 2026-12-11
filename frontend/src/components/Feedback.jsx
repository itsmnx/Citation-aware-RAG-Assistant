import { AlertTriangle } from "lucide-react";

export function ErrorNotice({ message, onRetry }) {
  return (
    <div role="alert" className="card flex items-start gap-3 border-red-500/40 p-4 text-sm">
      <AlertTriangle size={16} className="mt-0.5 shrink-0 text-red-500" />
      <div className="flex-1">{message}</div>
      {onRetry && <button className="btn" onClick={onRetry}>Retry</button>}
    </div>
  );
}

export function Loading({ label = "Loading" }) {
  return <p className="text-sm text-muted" role="status">{label}…</p>;
}

export function Empty({ children }) {
  return <p className="px-4 py-8 text-center text-sm text-muted">{children}</p>;
}
