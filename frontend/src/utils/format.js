// SQLite stores UTC timestamps as "YYYY-MM-DD HH:MM:SS" without a zone marker.
export function parseServerTime(value) {
  if (!value) return null;
  const date = new Date(value.replace(" ", "T") + "Z");
  return Number.isNaN(date.getTime()) ? null : date;
}

export function timeAgo(value, now = new Date()) {
  const date = parseServerTime(value);
  if (!date) return "";
  const seconds = Math.max(0, Math.floor((now - date) / 1000));
  if (seconds < 60) return "just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.floor(hours / 24);
  return `${days} d ago`;
}
