import { describe, expect, it } from "vitest";
import { parseServerTime, timeAgo } from "./format.js";

describe("timeAgo", () => {
  const now = new Date("2026-11-16T12:00:00Z");
  it("treats server timestamps as UTC", () => {
    expect(parseServerTime("2026-11-16 11:00:00").toISOString()).toBe("2026-11-16T11:00:00.000Z");
  });
  it("formats recent, minute, hour and day ranges", () => {
    expect(timeAgo("2026-11-16 11:59:30", now)).toBe("just now");
    expect(timeAgo("2026-11-16 11:45:00", now)).toBe("15 min ago");
    expect(timeAgo("2026-11-16 09:00:00", now)).toBe("3 h ago");
    expect(timeAgo("2026-11-13 12:00:00", now)).toBe("3 d ago");
  });
  it("returns an empty string for missing or invalid input", () => {
    expect(timeAgo(null, now)).toBe("");
    expect(timeAgo("not a date", now)).toBe("");
  });
});
