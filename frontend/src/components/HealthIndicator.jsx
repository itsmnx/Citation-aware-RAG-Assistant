// Small status dot + label. Pure: takes the health state as props.
export function describeHealth({ data, error, loading }) {
  if (loading) return { tone: "muted", label: "Checking backend…" };
  if (error) return { tone: "bad", label: "Backend unreachable" };
  if (data?.status === "healthy") return { tone: "good", label: `API healthy · database ${data.database}` };
  return { tone: "bad", label: `API unhealthy · database ${data?.database ?? "unknown"}` };
}

const DOT = { good: "bg-accent", bad: "bg-red-500", muted: "bg-muted" };

export default function HealthIndicator(props) {
  const { tone, label } = describeHealth(props);
  return (
    <span className="flex items-center gap-2 text-xs text-muted" role="status">
      <span className={`h-2 w-2 rounded-full ${DOT[tone]}`} />
      {label}
    </span>
  );
}
