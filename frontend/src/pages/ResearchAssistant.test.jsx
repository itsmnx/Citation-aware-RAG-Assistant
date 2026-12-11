import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { api } from "../services/api.js";
import ResearchAssistant from "./ResearchAssistant.jsx";

const passage = (number, cited) => ({
  id: `P${number}`, number, title: `Paper ${number}`, authors: [], year: 2024, url: null, doi: null,
  content_level: number === 2 ? "full_text" : "abstract", page: number === 2 ? 3 : null, text: `Passage text ${number}`,
  cited, scores: { final_rank: number, bm25: 1.2, semantic: 0.5, rrf: 0.03, reranker: 2.1 },
});

describe("Research Assistant page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(api, "answerStatus").mockResolvedValue({ provider: "groq", model: "m", configured: true, key_variable: "GROQ_API_KEY" });
  });

  it("shows the answer with citation chips, an uncited warning and the passages", async () => {
    vi.spyOn(api, "answer").mockResolvedValue({
      question: "q",
      answer: { abstained: false, sentences: [
        { index: 0, text: "Hybrid retrieval helps.", citations: [1] },
        { index: 1, text: "This one is unsupported.", citations: [] },
      ] },
      passages: [passage(1, true), passage(2, false)],
      warnings: ["1 sentence(s) carry no citation and are marked as uncited."],
      sufficiency: { passed: true },
      retrieval: { candidates_examined: 12, methods: ["bm25", "semantic", "hybrid_rrf"], semantic: { used: true },
        reranker: { used: true, candidate_count: 12 }, seconds: 0.4, searched_sources: null },
      llm: { provider: "groq", model: "m", seconds: 1.1 },
    });
    render(<MemoryRouter><ResearchAssistant /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Research question"), { target: { value: "Does hybrid retrieval help?" } });
    fireEvent.click(screen.getByRole("button", { name: /ask/i }));
    await waitFor(() => expect(screen.getByText("Hybrid retrieval helps.")).toBeInTheDocument());
    expect(api.answer).toHaveBeenCalledWith("Does hybrid retrieval help?", { scope: "all", search_sources: true });
    expect(screen.getByRole("button", { name: "Show passage P1" })).toBeInTheDocument();
    expect(screen.getByText("no citation")).toBeInTheDocument();
    expect(screen.getByText("Your PDF · page 3")).toBeInTheDocument();
    expect(screen.getByText("Cited")).toBeInTheDocument();
  });

  it("explains an abstention and a missing API key", async () => {
    api.answerStatus.mockResolvedValue({ provider: "groq", model: "m", configured: false, key_variable: "GROQ_API_KEY" });
    vi.spyOn(api, "answer").mockResolvedValue({
      answer: { abstained: true, sentences: [] }, passages: [], warnings: [],
      sufficiency: { passed: false, reason: "No retrieved passage shares a content word with the question." },
      retrieval: { candidates_examined: 0, methods: ["bm25"], semantic: { used: false, reason: "x" },
        reranker: { used: false }, seconds: 0, searched_sources: null },
      llm: { provider: "groq", model: "m" },
    });
    render(<MemoryRouter><ResearchAssistant /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(/No API key for/)).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText("Research question"), { target: { value: "volcano" } });
    fireEvent.click(screen.getByRole("button", { name: /ask/i }));
    await waitFor(() => expect(screen.getByText("Not enough evidence to answer.")).toBeInTheDocument());
  });
});
