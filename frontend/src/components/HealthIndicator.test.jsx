import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import HealthIndicator from "./HealthIndicator.jsx";

describe("HealthIndicator", () => {
  it("shows a healthy backend and connected database", () => {
    render(<HealthIndicator data={{ status: "healthy", database: "connected" }} />);
    expect(screen.getByRole("status")).toHaveTextContent("API healthy · database connected");
  });
  it("shows a disconnected database", () => {
    render(<HealthIndicator data={{ status: "unhealthy", database: "disconnected" }} />);
    expect(screen.getByRole("status")).toHaveTextContent("API unhealthy · database disconnected");
  });
  it("shows a clear error when the backend cannot be reached", () => {
    render(<HealthIndicator error="Cannot reach the backend." />);
    expect(screen.getByRole("status")).toHaveTextContent("Backend unreachable");
  });
  it("shows a checking state while loading", () => {
    render(<HealthIndicator loading />);
    expect(screen.getByRole("status")).toHaveTextContent("Checking backend");
  });
});
