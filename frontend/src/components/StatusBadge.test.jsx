import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import StatusBadge from "./StatusBadge.jsx";

describe("StatusBadge", () => {
  it("shows a readable label for known statuses", () => {
    render(<StatusBadge status="implemented" />);
    expect(screen.getByText("Implemented")).toBeInTheDocument();
  });
  it("falls back to the raw value for unknown statuses", () => {
    render(<StatusBadge status="blocked" />);
    expect(screen.getByText("blocked")).toBeInTheDocument();
  });
});
