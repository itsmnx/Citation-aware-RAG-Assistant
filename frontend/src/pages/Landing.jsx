import { Link } from "react-router-dom";
import { ArrowRight, FileSearch, Layers, ShieldCheck } from "lucide-react";
import ThemeToggle from "../components/ThemeToggle.jsx";

const FEATURES = [
  { icon: FileSearch, title: "Paper discovery", text: "Ask a research question in plain language and search Semantic Scholar, OpenAlex, arXiv and Crossref. No upload required." },
  { icon: Layers, title: "Hybrid retrieval", text: "BM25 keyword matching and semantic search, fused with reciprocal rank fusion and reordered by a cross-encoder." },
  { icon: ShieldCheck, title: "Citation verification", text: "Each claim in an answer is checked against the passage it cites and labelled as supported or not." },
];
const STEPS = ["Ask a question or add PDFs", "Papers are found and de-duplicated", "Relevant passages are retrieved and reranked", "An answer is written from that evidence", "Every cited claim is checked"];

export default function Landing() {
  return (
    <div className="mx-auto max-w-5xl px-6">
      <header className="flex h-16 items-center justify-between">
        <span className="text-sm font-semibold tracking-tight">Research Assistant</span>
        <ThemeToggle />
      </header>

      <section className="py-20 md:py-28">
        <p className="label">RAG Based Platform</p>
        <h1 className="mt-4 max-w-3xl text-4xl font-semibold leading-tight tracking-tight md:text-5xl">
          Research answers you can trace back to the source.
        </h1>
        <p className="mt-5 max-w-2xl text-muted">
          A citation-aware assistant for academic literature: it finds papers, retrieves the evidence,
          answers from that evidence only, and checks whether its own citations hold up.
        </p>
        <Link to="/dashboard" className="btn btn-primary mt-8">Get started <ArrowRight size={16} /></Link>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        {FEATURES.map(({ icon: Icon, title, text }) => (
          <div key={title} className="card p-5">
            <Icon size={18} className="text-accent" />
            <h2 className="mt-4 font-medium">{title}</h2>
            <p className="mt-2 text-sm text-muted">{text}</p>
          </div>
        ))}
      </section>

      <section className="py-20">
        <h2 className="label">How it works</h2>
        <ol className="mt-6 grid gap-px overflow-hidden rounded-lg border border-line bg-line md:grid-cols-5">
          {STEPS.map((step, i) => (
            <li key={step} className="bg-panel p-4">
              <span className="font-mono text-xs text-muted">{String(i + 1).padStart(2, "0")}</span>
              <p className="mt-2 text-sm">{step}</p>
            </li>
          ))}
        </ol>
        <p className="mt-4 text-xs text-muted">
          This is the planned pipeline. The current build is Phase 1 (system foundation); none of the steps above run yet.
        </p>
      </section>
    </div>
  );
}
