import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Info, Search as SearchIcon, Trash2 } from "lucide-react";
import PageHeader from "../components/PageHeader.jsx";
import { Empty, ErrorNotice, Loading } from "../components/Feedback.jsx";
import { EvidencePassages, PaperCard, RankingTable, SourceStatus } from "../components/SearchResults.jsx";
import { useApi } from "../hooks/useApi.js";
import { api } from "../services/api.js";
import { timeAgo } from "../utils/format.js";

const TABS = [
  { key: "ranking", label: "Evidence ranking" },
  { key: "indexed", label: "Indexed evidence" },
  { key: "papers", label: "Papers" },
];

function paperKey(paper) {
  const doi = paper.doi?.trim().toLowerCase().replace(/^https?:\/\/(dx\.)?doi\.org\//, "").replace(/^doi:/, "");
  if (doi) return `doi:${doi}`;
  if (paper.year != null) {
    const title = paper.title.normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
    if (title) return `title:${title}:${paper.year}`;
  }
  return `source:${paper.source}:${paper.source_id}`;
}

export default function Search() {
  const [params, setParams] = useSearchParams();
  const [text, setText] = useState(params.get("q") || "");
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState(null);
  const [retrievalError, setRetrievalError] = useState(null);
  const [result, setResult] = useState(null);
  const [indexed, setIndexed] = useState(null);
  const [savedKeys, setSavedKeys] = useState(() => new Set());
  const [tab, setTab] = useState("ranking");
  const lastAutoRun = useRef(null);
  const history = useApi(() => api.listQueries(10));
  const saved = useApi(api.readingList);

  useEffect(() => {
    const query = params.get("q") || "";
    setText(query);
    if (query && query !== lastAutoRun.current) {
      lastAutoRun.current = query;
      run(query);
    }
  }, [params]);

  const existingSavedKeys = new Set((saved.data?.papers || []).map((entry) => paperKey(entry.paper)));
  const run = async (value) => {
    const query = value.trim();
    if (!query) return;
    lastAutoRun.current = query;
    setSearching(true);
    setError(null);
    setRetrievalError(null);
    setResult(null);
    setIndexed(null);
    try {
      const searchResult = await api.search(query);
      setResult(searchResult);
      setParams({ q: query });
      history.reload();
      try {
        setIndexed(await api.retrieve(query));
      } catch (requestError) {
        setIndexed(null);
        setRetrievalError(requestError.message);
      }
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSearching(false);
    }
  };

  const savePaper = async (paper) => {
    setError(null);
    try {
      await api.savePaper(paper);
      setSavedKeys((current) => new Set([...current, paperKey(paper)]));
      saved.reload();
    } catch (requestError) {
      setError(requestError.message);
    }
  };

  const remove = async (id) => {
    try {
      await api.deleteQuery(id);
      history.reload();
    } catch (requestError) {
      setError(requestError.message);
    }
  };

  const ranking = result?.ranking;
  const unranked = result ? result.papers.filter((paper) => !paper.abstract) : [];

  return (
    <>
      <PageHeader title="Academic Search" subtitle="Search four academic sources and compare abstract retrieval methods." />

      <form onSubmit={(event) => { event.preventDefault(); run(text); }} className="flex gap-2">
        <input className="input" value={text} onChange={(event) => setText(event.target.value)} maxLength={1000}
          placeholder="e.g. How can retrieval-augmented generation reduce hallucinations?" aria-label="Research question" />
        <button className="btn btn-primary" type="submit" disabled={searching || !text.trim()}>
          <SearchIcon size={16} /> {searching ? "Searching…" : "Search"}
        </button>
      </form>
      {searching && <p className="mt-3 text-xs text-muted">Searching academic sources and ranking abstract passages. First model use may download model files.</p>}
      {error && <div className="mt-4"><ErrorNotice message={error} /></div>}

      {result && (
        <div className="mt-6 space-y-4">
          <SourceStatus sources={result.sources} total={result.total_retrieved}
            merged={result.duplicates_merged} unique={result.papers.length} />

          <div className="card flex items-start gap-3 p-4 text-sm">
            <Info size={16} className="mt-0.5 shrink-0 text-muted" />
            <div className="space-y-1">
              <p>
                Ranked {ranking.ranked.length} abstracts with BM25
                {ranking.semantic.used && ", semantic similarity and hybrid RRF"}
                {ranking.reranker?.used && ", then cross-encoder reranking"}.
                {!ranking.semantic.used && ` Semantic ranking is off: ${ranking.semantic.reason}.`}
                {ranking.reranker && !ranking.reranker.used && ` Reranking is off: ${ranking.reranker.reason}.`}
                {" "}{ranking.skipped_without_abstract > 0 && `${ranking.skipped_without_abstract} paper${ranking.skipped_without_abstract === 1 ? "" : "s"} without an abstract were not ranked.`}
              </p>
              <p className="text-xs text-muted">
                The persistent index contains paper abstracts only. PDF processing, answer generation and citation verification are not implemented.
              </p>
            </div>
          </div>

          <div className="flex gap-1 border-b border-line" role="tablist">
            {TABS.map((item) => (
              <button key={item.key} role="tab" aria-selected={tab === item.key} onClick={() => setTab(item.key)}
                className={`-mb-px border-b-2 px-3 py-2 text-sm ${tab === item.key ? "border-ink font-medium" : "border-transparent text-muted hover:text-ink"}`}>
                {item.label}
              </button>
            ))}
          </div>

          {tab === "ranking" && (
            <>
              {ranking.ranked.length > 0
                ? <RankingTable ranking={ranking} papers={result.papers} />
                : <Empty>No abstracts to rank. Try a broader query or check the source status.</Empty>}
              {ranking.semantic.used && (
                <p className="text-xs text-muted">
                  Rank 1 = best. Hybrid RRF score = 1/(k + BM25 rank) + 1/(k + semantic rank), k = {ranking.rrf_k}.
                </p>
              )}
            </>
          )}

          {tab === "indexed" && (
            <>
              {retrievalError && <ErrorNotice message={retrievalError} />}
              {!retrievalError && !indexed && <Loading />}
              {indexed && (
                <>
                  <p className="text-xs text-muted">
                    Searching {indexed.corpus.chunks_examined} indexed chunks across {indexed.corpus.papers} papers.
                    {indexed.corpus.truncated && " The index result set is capped; refine your query to narrow it."}
                  </p>
                  <EvidencePassages ranking={indexed.ranking} />
                </>
              )}
            </>
          )}

          {tab === "papers" && (
            <div className="space-y-3">
              {result.papers.length === 0 && <Empty>No papers found. Try fewer or more general words.</Empty>}
              {ranking.ranked.map((row) => {
                const paper = result.papers[row.paper_index];
                return (
                  <PaperCard key={`${paper.source}-${paper.source_id}`} paper={paper} rank={row.final_rank}
                    isSaved={existingSavedKeys.has(paperKey(paper)) || savedKeys.has(paperKey(paper))}
                    onSave={savePaper} />
                );
              })}
              {unranked.map((paper) => (
                <PaperCard key={`${paper.source}-${paper.source_id}`} paper={paper}
                  isSaved={existingSavedKeys.has(paperKey(paper)) || savedKeys.has(paperKey(paper))}
                  onSave={savePaper} />
              ))}
            </div>
          )}
        </div>
      )}

      <section className="card mt-8">
        <h2 className="label border-b border-line px-4 py-3">Recent searches</h2>
        {history.loading && <div className="p-4"><Loading /></div>}
        {history.error && <div className="p-4"><ErrorNotice message={history.error} onRetry={history.reload} /></div>}
        {history.data && history.data.queries.length === 0 && <Empty>No searches yet.</Empty>}
        {history.data && history.data.queries.length > 0 && (
          <ul className="divide-y divide-line">
            {history.data.queries.map((query) => (
              <li key={query.id} className="flex items-center gap-4 px-4 py-3 text-sm">
                <button className="flex-1 text-left hover:underline" onClick={() => { setText(query.text); run(query.text); }}>{query.text}</button>
                <span className="shrink-0 text-xs text-muted">{timeAgo(query.created_at)}</span>
                <button className="text-muted hover:text-red-500" onClick={() => remove(query.id)} aria-label={`Delete query: ${query.text}`}>
                  <Trash2 size={15} />
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
