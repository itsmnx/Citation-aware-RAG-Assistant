import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { api } from "../services/api.js";
import PdfLibrary from "./PdfLibrary.jsx";

describe("PDF Library page", () => {
  it("lists documents and uploads a new PDF", async () => {
    vi.spyOn(api, "documents").mockResolvedValue({ documents: [
      { id: 1, title: "Existing paper", filename: "a.pdf", page_count: 4, chunk_count: 9, size_bytes: 2048, authors: [] },
    ] });
    vi.spyOn(api, "uploadDocument").mockResolvedValue({ created: true,
      document: { id: 2, title: "New paper", page_count: 2, chunk_count: 3 } });
    render(<MemoryRouter><PdfLibrary /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText("Existing paper")).toBeInTheDocument());
    expect(screen.getByText(/4 pages · 9 passages/)).toBeInTheDocument();

    const file = new File(["%PDF-1.4"], "new.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText("PDF file"), { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: /upload/i }));
    await waitFor(() => expect(api.uploadDocument).toHaveBeenCalledWith(file, ""));
    await waitFor(() => expect(screen.getByText(/2 pages split into 3 passages/)).toBeInTheDocument());
  });
});
