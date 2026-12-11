import { BookmarkPlus, ExternalLink, FileText, Trash2 } from "lucide-react";

const SOURCE_LABELS = {
  openalex: "OpenAlex",
  arxiv: "arXiv",
  crossref: "Crossref",
  semantic_scholar: "Semantic Scholar",
};
export const sourceLabel = (name) => SOURCE_LABELS[name] || name;

function externalUrl(value) {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:" ? value : null;
  } catch {
    return null;
  }
}

export function SourceStatus({ sources, total, merged, unique }) {
  return (
    <div className="card flex flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 text-sm">
      {sources.map((s) => (
        <span key={s.name} className="flex items-center gap-2">
          <span className={`h-2 w-2 rounded-full ${s.ok ? "bg-accent" : "bg-red-500"}`} />
          <span className="font-medium">{sourceLabel(s.name)}</span>
          <span className="text-muted">{s.ok ? `${s.count} paper${s.count === 1 ? "" : "s"} · ${s.seconds}s` : s.error}</span>
        </span>
      ))}
      <span className="text-muted">
        {total} retrieved · {merged} duplicate{merged === 1 ? "" : "s"} merged · {unique} unique
      </span>
    </div>
  );
}

export function PaperCard({ paper, rank, isSaved = false, onSave, onRemove }) {
  const paperUrl = externalUrl(paper.url);
  const pdfUrl = externalUrl(paper.pdf_url);
  return (
    <article className="card p-4">
      <div className="flex items-start justify-between gap-4">
        <h3 className="font-medium leading-snug">
          {rank && <span className="mr-2 font-mono text-xs text-muted">#{rank}</span>}
          {paperUrl ? (
            <a href={paperUrl} target="_blank" rel="noreferrer" className="hover:underline">{paper.title}</a>
          ) : paper.title}
        </h3>
        <div className="flex shrink-0 gap-1">
          {paper.sources.map((s) => (
            <span key={s} className="rounded-full border border-line px-2 py-0.5 text-xs text-muted">{sourceLabel(s)}</span>
          ))}
        </div>
      </div>
      <p className="mt-1 text-xs text-muted">
        {[paper.authors.slice(0, 4).join(", ") + (paper.authors.length > 4 ? " et al." : ""), paper.year, paper.venue]
          .filter(Boolean).join(" · ")}
      </p>
      {paper.abstract ? (
        <p className="mt-3 line-clamp-3 text-sm text-ink/90">{paper.abstract}</p>
      ) : (
        <p className="mt-3 text-sm italic text-muted">No abstract available from the source (metadata only).</p>
      )}
      <div className="mt-3 flex flex-wrap items-center gap-4 text-xs">
        <span className="rounded border border-line px-1.5 py-0.5 text-muted">
          {paper.content_level === "abstract" ? "Abstract only" : "Metadata only"}
        </span>
        {paper.doi && (
          <a href={`https://doi.org/${paper.doi}`} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-muted hover:text-ink">
            <ExternalLink size={12} /> DOI {paper.doi}
          </a>
        )}
        {pdfUrl && (
          <a href={pdfUrl} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-muted hover:text-ink">
            <FileText size={12} /> Open-access PDF
          </a>
        )}
        {onSave && (
          <button type="button" className="flex items-center gap-1 text-muted hover:text-ink"
            onClick={() => onSave(paper)} disabled={isSaved}>
            <BookmarkPlus size={13} /> {isSaved ? "In reading list" : "Save paper"}
          </button>
        )}
        {onRemove && (
          <button type="button" className="flex items-center gap-1 text-muted hover:text-red-500" onClick={onRemove}>
            <Trash2 size={13} /> Remove from reading list
          </button>
        )}
      </div>
    </article>
  );
}

const rankCell = (value) => (value == null ? <span className="text-muted">—</span> : value);

export function RankingTable({ ranking, papers }) {
  const semantic = ranking.semantic.used;
  const reranked = ranking.reranker?.used;
  return (
    <div className="card overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line text-xs uppercase tracking-wider text-muted">
          <tr>
            <th className="px-4 py-3 font-medium">{semantic ? "Hybrid rank" : "Rank"}</th>
            <th className="px-4 py-3 font-medium">Paper</th>
            <th className="px-4 py-3 text-right font-medium">BM25 rank</th>
            <th className="px-4 py-3 text-right font-medium">BM25 score</th>
            <th className="px-4 py-3 text-right font-medium">Semantic rank</th>
            <th className="px-4 py-3 text-right font-medium">Cosine</th>
            <th className="px-4 py-3 text-right font-medium">RRF score</th>
            {reranked && <th className="px-4 py-3 text-right font-medium">Cross-encoder rank / score</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {ranking.ranked.map((r) => {
            const paper = papers[r.paper_index];
            const moved = semantic && r.bm25_rank !== r.semantic_rank;
            return (
              <tr key={r.paper_index}>
                <td className="px-4 py-2.5 font-mono font-medium">{r.final_rank}</td>
                <td className="max-w-md px-4 py-2.5">
                  <span className="line-clamp-2">{paper.title}</span>
                  <span className="text-xs text-muted">{paper.year} · {paper.sources.map(sourceLabel).join(", ")}</span>
                </td>
                <td className="px-4 py-2.5 text-right font-mono">{rankCell(r.bm25_rank)}</td>
                <td className="px-4 py-2.5 text-right font-mono text-muted">{r.bm25_score.toFixed(2)}</td>
                <td className={`px-4 py-2.5 text-right font-mono ${moved ? "text-accent" : ""}`}>{rankCell(r.semantic_rank)}</td>
                <td className="px-4 py-2.5 text-right font-mono text-muted">{r.semantic_score == null ? "—" : r.semantic_score.toFixed(3)}</td>
                <td className="px-4 py-2.5 text-right font-mono">{r.rrf_score == null ? "—" : r.rrf_score.toFixed(5)}</td>
                {reranked && (
                  <td className="px-4 py-2.5 text-right font-mono">
                    {r.reranker_score == null ? "—" : `#${r.reranker_rank} / ${r.reranker_score.toFixed(3)}`}
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function EvidencePassages({ ranking }) {
  if (!ranking.ranked.length) return <p className="card p-4 text-sm text-muted">No indexed passages (abstracts or uploaded PDFs) match this query yet.</p>;
  return (
    <ol className="space-y-3">
      {ranking.ranked.map((row) => (
        <li key={`${row.paper_id}-${row.chunk_index}`} className="card p-4">
          <div className="flex items-start justify-between gap-4">
            <h3 className="font-medium">
              {externalUrl(row.paper.url)
                ? <a href={externalUrl(row.paper.url)} target="_blank" rel="noreferrer" className="hover:underline">{row.paper.title}</a>
                : row.paper.title}
            </h3>
            <span className="shrink-0 font-mono text-xs text-muted">#{row.final_rank}</span>
          </div>
          <p className="mt-1 text-xs text-muted">
            {row.paper.content_level === "full_text"
              ? `Your PDF${row.page ? ` · page ${row.page}` : ""}`
              : `${row.paper.year || "Year unknown"} · ${(row.paper.sources || []).join(", ")}`}
          </p>
          <p className="mt-3 text-sm">{row.text}</p>
          <p className="mt-2 text-xs text-muted">
            BM25 #{row.bm25_rank}
            {row.semantic_rank != null && ` · Semantic #${row.semantic_rank}`}
            {row.reranker_rank != null && ` · Cross-encoder #${row.reranker_rank}`}
          </p>
        </li>
      ))}
    </ol>
  );
}
