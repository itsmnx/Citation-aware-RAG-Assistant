import { describe, expect, it } from "vitest";
import { toMessage } from "./api.js";

describe("toMessage", () => {
  it("prefers the message sent by the API", () => {
    const error = { response: { status: 400, data: { error: { message: "'text' is required." } } } };
    expect(toMessage(error)).toBe("'text' is required.");
  });
  it("explains an unreachable backend", () => {
    expect(toMessage({ request: {} })).toMatch(/Cannot reach the backend/);
  });
  it("explains a proxy or server failure without an API body", () => {
    expect(toMessage({ request: {}, response: { status: 502, data: "" } })).toMatch(/not responding correctly/);
  });
  it("falls back to the raw message", () => {
    expect(toMessage({ message: "timeout" })).toBe("timeout");
  });
});
