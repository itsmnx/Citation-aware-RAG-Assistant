import { render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { api } from "../services/api.js";
import Search from "./Search.jsx";

describe("Academic Search page", () => {
  beforeEach(() => {
    vi.spyOn(api, "listQueries").mockResolvedValue({ queries: [] });
    vi.spyOn(api, "readingList").mockResolvedValue({ papers: [] });
    vi.spyOn(api, "search").mockResolvedValue({
      sources: [],
      total_retrieved: 0,
      duplicates_merged: 0,
      papers: [],
      ranking: {
        methods: ["bm25"],
        semantic: { used: false, reason: "not installed" },
        reranker: { used: false, reason: "not installed" },
        rrf_k: 60,
        ranked: [],
        skipped_without_abstract: 0,
      },
    });
    vi.spyOn(api, "retrieve").mockResolvedValue({
      corpus: { papers: 0, chunks: 0, chunks_examined: 0, truncated: false },
      ranking: { ranked: [] },
    });
  });

  it("automatically runs a dashboard query from the URL exactly once", async () => {
    render(
      <MemoryRouter initialEntries={["/search?q=from+dashboard"]}>
        <Routes><Route path="/search" element={<Search />} /></Routes>
      </MemoryRouter>,
    );
    await waitFor(() => expect(api.search).toHaveBeenCalledTimes(1));
    expect(api.search).toHaveBeenCalledWith("from dashboard");
    await waitFor(() => expect(api.retrieve).toHaveBeenCalledWith("from dashboard"));
  });
});
