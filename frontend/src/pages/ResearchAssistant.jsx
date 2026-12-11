import { useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Info, MessageSquare } from "lucide-react";
import PageHeader from "../components/PageHeader.jsx";
import { ErrorNotice } from "../components/Feedback.jsx";
import { useApi } from "../hooks/useApi.js";
import { api } from "../services/api.js";

function externalUrl(url) {
  return typeof url === "string" && /^https?:\/\//i.test(url) ? url : null;
}

function score(value, digits = 3) {
  return value == null ? "–" : Number(value).toFixed(digits);
}

function CitationChip({ number, active, onSelect }) {
  return (
    <button type="button" onClick={() => onSelect(number)}
      className={`mx-0.5 rounded border px-1 font-mono text-[11px] align-[1px] ${active ? "border-accent bg-accent/15 text-accent" : "border-line text-muted hover:text-ink"}`}
      aria-label={`Show passage P${number}`}>
      P{number}
    </button>
  );
}

function Answer({ result, active, onSelect }) {
  const answer = result.answer;
  if (answer.abstained) {
    return (
      <div className="card flex items-start gap-3 border-amber-500/40 p-4 text-sm">
        <AlertTriangle size={16} className="mt-0.5 shrink-0 text-amber-500" />
        <div>
          <p className="font-medium">Not enough evidence to answer.</p>
          <p className="mt-1 text-muted">
            {result.sufficiency?.passed === false
              ? result.sufficiency.reason
              : "The model reported that the retrieved passages do not answer the question."}
            {" "}Try other words, search the academic sources, or upload a relevant PDF.
          </p>
        </div>
      </div>
    );
  }
  return (
    <div className="card p-5">
      <p className="text-[15px] leading-7">
        {answer.sentences.map((sentence) => (
          <span key={sentence.index}>
            <span className={sentence.citations.length ? "" : "underline decoration-amber-500 decoration-dotted underline-offset-4"}
              title={sentence.citations.length ? undefined : "No citation: this sentence is not backed by a passage"}>
              {sentence.text}
            </span>
            {sentence.citations.map((n) => <CitationChip key={n} number={n} active={active === n} onSelect={onSelect} />)}
            {!sentence.citations.length && <span className="ml-1 text-[11px] text-amber-500">no citation</span>}
            {" "}
          </span>
        ))}
      </p>
    </div>
  );
}

function Passage({ passage, active }) {
  const url = externalUrl(passage.url) || (passage.doi ? `https://doi.org/${passage.doi}` : null);
  const where = passage.content_level === "full_text"
    ? `Your PDF${passage.page ? ` · page ${passage.page}` : ""}`
    : `Abstract${passage.year ? ` · ${passage.year}` : ""}`;
  return (
    <li id={`passage-P${passage.number}`}
      className={`card p-4 transition-colors ${active ? "border-accent ring-1 ring-accent/40" : ""}`}>
      <div className="flex items-start gap-3">
        <span className="shrink-0 rounded border border-line px-1.5 font-mono text-xs">P{passage.number}</span>
        <div className="min-w-0 flex-1">
          <h3 className="font-medium leading-snug">
            {url ? <a href={url} target="_blank" rel="noreferrer" className="hover:underline">{passage.title}</a> : passage.title}
          </h3>
          <p className="mt-1 text-xs text-muted">
            {where}
            {passage.authors?.length > 0 && ` · ${passage.authors.slice(0, 3).join(", ")}${passage.authors.length > 3 ? " et al." : ""}`}
          </p>
        </div>
        <span className={`shrink-0 rounded-full border px-2 py-0.5 text-xs ${passage.cited ? "border-accent/40 text-accent" : "border-line text-muted"}`}>
          {passage.cited ? "Cited" : "Not cited"}
        </span>
      </div>
      <p className="mt-3 text-sm leading-6">{passage.text}</p>
      <p className="mt-2 font-mono text-xs text-muted">
        rank #{passage.scores.final_rank} · BM25 {score(passage.scores.bm25, 2)} · cosine {score(passage.scores.semantic)}
        {" "}· RRF {score(passage.scores.rrf, 4)} · cross-encoder {score(passage.scores.reranker)}
      </p>
    </li>
  );
}

export default function ResearchAssistant() {
  const status = useApi(api.answerStatus);
  const [question, setQuestion] = useState("");
  const [scope, setScope] = useState("all");
  const [searchSources, setSearchSources] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [active, setActive] = useState(null);

  const ask = async (event) => {
    event.preventDefault();
    const text = question.trim();
    if (!text) return;
    setLoading(true);
    setError(null);
    setResult(null);
    setActive(null);
    try {
      setResult(await api.answer(text, { scope, search_sources: scope === "all" && searchSources }));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  };

  const select = (number) => {
    setActive(number);
    document.getElementById(`passage-P${number}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  const llm = status.data;
  const retrieval = result?.retrieval;

  return (
    <>
      <PageHeader title="Research Assistant"
        subtitle="Answers are written only from retrieved passages, with a passage citation after every sentence." />

      {llm && !llm.configured && (
        <div className="mb-4 card flex items-start gap-3 border-amber-500/40 p-4 text-sm">
          <AlertTriangle size={16} className="mt-0.5 shrink-0 text-amber-500" />
          <p>
            No API key for <span className="font-medium">{llm.provider}</span>. Add <code>{llm.key_variable}=…</code> to the
            project's <code>.env</code> and restart the backend. Retrieval still works; only the written answer needs the key.
          </p>
        </div>
      )}

      <form onSubmit={ask} className="card space-y-3 p-4">
        <textarea className="input min-h-[84px] resize-y" value={question} maxLength={1000}
          placeholder="e.g. Does hybrid retrieval improve evidence recall for scientific claims?"
          aria-label="Research question" onChange={(event) => setQuestion(event.target.value)} />
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
          <label className="flex items-center gap-2">
            <input type="radio" name="scope" checked={scope === "all"} onChange={() => setScope("all")} />
            Academic sources + my PDFs
          </label>
          <label className="flex items-center gap-2">
            <input type="radio" name="scope" checked={scope === "documents"} onChange={() => setScope("documents")} />
            Only my PDFs
          </label>
          <label className={`flex items-center gap-2 ${scope !== "all" ? "opacity-50" : ""}`}>
            <input type="checkbox" checked={searchSources} disabled={scope !== "all"}
              onChange={(event) => setSearchSources(event.target.checked)} />
            Search the four academic sources first
          </label>
          <button type="submit" className="btn btn-primary ml-auto" disabled={loading || !question.trim()}>
            <MessageSquare size={16} /> {loading ? "Working…" : "Ask"}
          </button>
        </div>
      </form>

      {loading && (
        <p className="mt-4 text-sm text-muted" role="status">
          Searching, ranking passages (BM25 + embeddings, RRF, cross-encoder) and writing the answer… The first run downloads the models.
        </p>
      )}
      {error && <div className="mt-4"><ErrorNotice message={error} /></div>}

      {result && (
        <div className="mt-6 space-y-4">
          <Answer result={result} active={active} onSelect={select} />

          {result.warnings.length > 0 && (
            <ul className="space-y-1 text-xs text-amber-600 dark:text-amber-400">
              {result.warnings.map((warning) => <li key={warning}>• {warning}</li>)}
            </ul>
          )}

          <div className="card flex items-start gap-3 p-3 text-xs text-muted">
            <Info size={14} className="mt-0.5 shrink-0" />
            <p>
              Citations are checked for format only: every sentence must cite an existing passage. Whether the passage
              actually supports the sentence (claim verification, Phase 6) is not implemented yet, so read the cited passages.
            </p>
          </div>

          {result.passages.length > 0 && (
            <>
              <h2 className="label pt-2">Evidence passages</h2>
              <ol className="space-y-3">
                {result.passages.map((passage) => <Passage key={passage.id} passage={passage} active={active === passage.number} />)}
              </ol>
            </>
          )}

          <p className="text-xs text-muted">
            Ranked {retrieval.candidates_examined} indexed passages with {retrieval.methods.join(", ").replaceAll("_", " ")}
            {!retrieval.semantic.used && ` (semantic off: ${retrieval.semantic.reason})`}
            {retrieval.reranker.used && `; cross-encoder reranked the top ${retrieval.reranker.candidate_count}`}
            {" "}in {retrieval.seconds}s
            {retrieval.searched_sources && `; academic sources returned ${retrieval.searched_sources.unique} new papers`}
            {result.llm?.seconds != null && `; ${result.llm.provider} (${result.llm.model}) answered in ${result.llm.seconds}s`}.
            {" "}<Link to="/library" className="underline">Manage PDFs</Link>
          </p>
        </div>
      )}
    </>
  );
}
