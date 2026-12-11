const STYLES = {
  implemented: "border-accent/40 text-accent",
  partial: "border-amber-500/40 text-amber-500",
  pending: "border-line text-muted",
};
const LABELS = { implemented: "Implemented", partial: "Partial", pending: "Pending" };

export default function StatusBadge({ status }) {
  return (
    <span className={`inline-block rounded-full border px-2 py-0.5 text-xs ${STYLES[status] || STYLES.pending}`}>
      {LABELS[status] || status}
    </span>
  );
}
