import axios from "axios";

// The only module that talks to the backend. Everything goes through the
// versioned REST API; the browser never holds credentials.
const http = axios.create({ baseURL: "/api/v1", timeout: 15000 });

export function toMessage(error) {
  if (error.response?.data?.error?.message) return error.response.data.error.message;
  if (error.request && !error.response) return "Cannot reach the backend. Is the Flask server running on port 5000?";
  if (error.response?.status >= 500) return "The backend is not responding correctly. Is the Flask server running on port 5000?";
  return error.message || "Unknown error";
}

http.interceptors.response.use(
  (response) => response.data,
  (error) => Promise.reject(new Error(toMessage(error)))
);

export const api = {
  // 503 is a valid health answer ("unhealthy"), so it is not treated as a failure.
  health: () => http.get("/health", { validateStatus: (s) => s === 200 || s === 503 }),
  status: () => http.get("/status"),
  dashboard: () => http.get("/dashboard"),
  listQueries: (limit = 20) => http.get("/queries", { params: { limit } }),
  createQuery: (text) => http.post("/queries", { text }),
  deleteQuery: (id) => http.delete(`/queries/${id}`),
  // Long timeout: the first semantic search loads the embedding model.
  search: (query) => http.post("/search", { query }, { timeout: 180000 }),
  retrieve: (query) => http.post("/retrieve", { query }, { timeout: 180000 }),
  readingList: () => http.get("/reading-list"),
  savePaper: (paper) => http.post("/reading-list", { paper }),
  removeSavedPaper: (id) => http.delete(`/reading-list/${id}`),
  // PDF Library (Phase 3). Long timeout: extraction and first-time embedding of a large PDF take a while.
  documents: () => http.get("/documents"),
  uploadDocument: (file, title) => {
    const form = new FormData();
    form.append("file", file);
    if (title) form.append("title", title);
    return http.post("/documents", form, { timeout: 300000 });
  },
  deleteDocument: (id) => http.delete(`/documents/${id}`),
  // Research Assistant (Phase 5): searching sources, ranking and the LLM call together can take minutes.
  answer: (question, options = {}) => http.post("/answer", { question, ...options }, { timeout: 300000 }),
  answerStatus: () => http.get("/answer/status"),
};
