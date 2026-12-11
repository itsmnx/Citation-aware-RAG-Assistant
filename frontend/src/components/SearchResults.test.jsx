import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { PaperCard, RankingTable, SourceStatus } from "./SearchResults.jsx";

const paper = {
  title: "Example paper", source: "openalex", source_id: "W1", sources: ["arxiv", "openalex"],
  authors: ["A", "B", "C", "D", "E"], year: 2024, venue: "Venue", abstract: "Some abstract",
  doi: "10.1/x", url: "https://example.org", pdf_url: null, content_level: "abstract",
};

describe("search result components", () => {
  it("shows source status, including a failed source", () => {
    render(<SourceStatus total={3} merged={1} unique={2} sources={[
      { name: "openalex", ok: true, count: 3, seconds: 1.2, error: null },
      { name: "arxiv", ok: false, count: 0, seconds: 0.5, error: "arxiv returned HTTP 503" },
    ]} />);
    expect(screen.getByText("3 papers · 1.2s")).toBeInTheDocument();
    expect(screen.getByText("arxiv returned HTTP 503")).toBeInTheDocument();
    expect(screen.getByText(/1 duplicate merged/)).toBeInTheDocument();
  });

  it("labels what text the system holds for a paper", () => {
    render(<PaperCard paper={paper} rank={1} />);
    expect(screen.getByText("Abstract only")).toBeInTheDocument();
    expect(screen.getByText(/A, B, C, D et al\./)).toBeInTheDocument();
    render(<PaperCard paper={{ ...paper, abstract: null, content_level: "metadata", source_id: "W2" }} />);
    expect(screen.getByText("Metadata only")).toBeInTheDocument();
  });

  it("allows papers to be saved and shows saved state", () => {
    const onSave = vi.fn();
    render(<PaperCard paper={paper} onSave={onSave} />);
    fireEvent.click(screen.getByRole("button", { name: "Save paper" }));
    expect(onSave).toHaveBeenCalledWith(paper);
    render(<PaperCard paper={paper} onSave={onSave} isSaved />);
    expect(screen.getByRole("button", { name: "In reading list" })).toBeDisabled();
  });

  it("does not render non-http provider links", () => {
    render(<PaperCard paper={{
      ...paper, title: "Unsafe link paper", url: "javascript:alert(1)", pdf_url: "data:text/html,test",
    }} />);
    expect(screen.queryByRole("link", { name: "Unsafe link paper" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Open-access PDF/ })).not.toBeInTheDocument();
  });

  it("shows per-method ranks, with dashes when semantic search is off", () => {
    const row = { paper_index: 0, final_rank: 1, bm25_rank: 1, bm25_score: 2.5,
      semantic_rank: null, semantic_score: null, rrf_score: null };
    render(<RankingTable papers={[paper]} ranking={{ semantic: { used: false }, ranked: [row] }} />);
    expect(screen.getByText("Rank")).toBeInTheDocument();
    expect(screen.getAllByText("—").length).toBe(3);
  });

  it("displays cross-encoder scores when reranking ran", () => {
    const row = { paper_index: 0, final_rank: 1, bm25_rank: 1, bm25_score: 2.5,
      semantic_rank: 1, semantic_score: 0.9, rrf_score: 0.03, reranker_rank: 1, reranker_score: 1.2 };
    render(<RankingTable papers={[paper]} ranking={{
      semantic: { used: true }, reranker: { used: true }, ranked: [row],
    }} />);
    expect(screen.getByText("Cross-encoder rank / score")).toBeInTheDocument();
    expect(screen.getByText("#1 / 1.200")).toBeInTheDocument();
  });
});
