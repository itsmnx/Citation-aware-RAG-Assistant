"""Experiment E1: BM25 vs semantic (dense) vs hybrid (RRF) retrieval.

Runs on a BEIR benchmark (default: SciFact), which has expert relevance labels
(the "answer key"), and reports Recall@10, MRR@10 and nDCG@10 for each method.

Usage (from the project-code folder):
    python experiments/retrieval_baselines.py
    python experiments/retrieval_baselines.py --dataset nfcorpus
    python experiments/retrieval_baselines.py --max-seq-length 512     (truncation check)
    python experiments/retrieval_baselines.py --model BAAI/bge-small-en-v1.5

Outputs go to experiments/results/<dataset>/<run name>/ (one folder per setting):
    summary.csv           one row per method (the table for the paper)
    per_query.csv         one row per query and method (significance tests, error analysis)
    rrf_sensitivity.csv   hybrid scores for several RRF k values (robustness check)
    config.json           the exact settings of the run

All settings are fixed below and printed with the results, so the run can be
repeated exactly. Do not change them after seeing the numbers.
"""
import argparse
import csv
import io
import json
import math
import re
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

# Verify HTTPS certificates with the operating system's certificate store
# (Windows, macOS) instead of Python's bundled list. This fixes
# "CERTIFICATE_VERIFY_FAILED" on many Windows machines; verification stays on.
try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
RESULTS_DIR = HERE / "results"
BEIR_URL = "https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/{name}.zip"

# Fixed experiment settings
DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CANDIDATES = 100   # documents taken from each retriever before fusion
RRF_K = 60         # RRF smoothing constant, as in SciRet and the three-stage paper
EVAL_K = 10        # cut-off for Recall, MRR and nDCG

STOPWORDS = set(
    "a an and are as at be by for from has have in is it its of on or that the to was were "
    "which with this these those than then there their they we our you your not no can may".split()
)


# ----------------------------------------------------------------- data
def download_beir(name: str) -> Path:
    """Download and unzip a BEIR dataset once; return its folder."""
    target = DATA_DIR / name
    if (target / "corpus.jsonl").exists():
        return target
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    url = BEIR_URL.format(name=name)
    print(f"Downloading {url} ...")
    with urllib.request.urlopen(url, timeout=120) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    archive.extractall(DATA_DIR)
    return target


def load_beir(folder: Path, split: str = "test"):
    """Return (doc_ids, doc_texts, queries{qid: text}, qrels{qid: {doc_id: grade}})."""
    doc_ids, doc_texts = [], []
    with open(folder / "corpus.jsonl", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            doc_ids.append(str(row["_id"]))
            doc_texts.append(f"{row.get('title', '')}. {row.get('text', '')}".strip(". "))
    all_queries = {}
    with open(folder / "queries.jsonl", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            all_queries[str(row["_id"])] = row["text"]
    qrels = {}
    with open(folder / "qrels" / f"{split}.tsv", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter="\t")
        next(reader)  # header
        for qid, did, score in reader:
            if int(score) > 0:
                qrels.setdefault(str(qid), {})[str(did)] = int(score)
    queries = {qid: all_queries[qid] for qid in qrels if qid in all_queries}
    return doc_ids, doc_texts, queries, qrels


# ------------------------------------------------------------ retrievers
def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


class BM25Retriever:
    def __init__(self, doc_texts):
        from rank_bm25 import BM25Okapi  # k1=1.5, b=0.75 (library defaults)
        self.index = BM25Okapi([tokenize(t) for t in doc_texts])

    def search(self, query: str, top_n: int) -> list[int]:
        scores = self.index.get_scores(tokenize(query))
        return list(np.argsort(-scores, kind="stable")[:top_n])


class DenseRetriever:
    """Bi-encoder + exact inner-product search on L2-normalised vectors
    (identical ranking to FAISS IndexFlatIP)."""

    def __init__(self, doc_texts, encode):
        self.encode = encode  # callable: list[str] -> np.ndarray (n, dim), L2-normalised
        self.doc_vecs = encode(doc_texts)

    def search(self, query: str, top_n: int) -> list[int]:
        scores = self.doc_vecs @ self.encode([query])[0]
        return list(np.argsort(-scores, kind="stable")[:top_n])


def rrf_fuse(rankings: list[list[int]], k: int = RRF_K, top_n: int = CANDIDATES) -> list[int]:
    """Reciprocal Rank Fusion: score(d) = sum over lists of 1 / (k + rank), rank starting at 1."""
    scores = {}
    for ranking in rankings:
        for rank, doc in enumerate(ranking, start=1):
            scores[doc] = scores.get(doc, 0.0) + 1.0 / (k + rank)
    return sorted(scores, key=lambda d: (-scores[d], d))[:top_n]


# --------------------------------------------------------------- metrics
def recall_at_k(ranked: list[str], relevant: dict, k: int) -> float:
    return len(set(ranked[:k]) & set(relevant)) / len(relevant)


def mrr_at_k(ranked: list[str], relevant: dict, k: int) -> float:
    for rank, doc in enumerate(ranked[:k], start=1):
        if doc in relevant:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(ranked: list[str], relevant: dict, k: int) -> float:
    dcg = sum(relevant.get(doc, 0) / math.log2(i + 2) for i, doc in enumerate(ranked[:k]))
    ideal = sorted(relevant.values(), reverse=True)[:k]
    idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


METRICS = {f"Recall@{EVAL_K}": recall_at_k, f"MRR@{EVAL_K}": mrr_at_k, f"nDCG@{EVAL_K}": ndcg_at_k}


# ------------------------------------------------------------ experiment
RRF_SWEEP = (10, 30, 60, 100)  # robustness check only; the reported hybrid uses --rrf-k


def run(doc_ids, doc_texts, queries, qrels, encode, rrf_k: int = RRF_K, rrf_sweep=RRF_SWEEP):
    """Returns (summary, per_query, timings, rrf_sensitivity)."""
    timings = {}
    t0 = time.perf_counter()
    bm25 = BM25Retriever(doc_texts)
    timings["BM25 index (s)"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    dense = DenseRetriever(doc_texts, encode)
    timings["Dense index (s)"] = time.perf_counter() - t0

    per_query = []
    sweep_scores = {k: {m: [] for m in METRICS} for k in rrf_sweep}
    for qid, text in queries.items():
        b = bm25.search(text, CANDIDATES)
        d = dense.search(text, CANDIDATES)
        runs = {"BM25": b, "Dense": d, "Hybrid (RRF)": rrf_fuse([b, d], k=rrf_k)}
        for method, ranking in runs.items():
            ranked_ids = [doc_ids[i] for i in ranking]
            row = {"query_id": qid, "query": text, "method": method}
            for name, fn in METRICS.items():
                row[name] = fn(ranked_ids, qrels[qid], EVAL_K)
            per_query.append(row)
        for k in rrf_sweep:
            ranked_ids = [doc_ids[i] for i in rrf_fuse([b, d], k=k)]
            for name, fn in METRICS.items():
                sweep_scores[k][name].append(fn(ranked_ids, qrels[qid], EVAL_K))

    summary = []
    for method in ("BM25", "Dense", "Hybrid (RRF)"):
        rows = [r for r in per_query if r["method"] == method]
        summary.append({"method": method, **{m: float(np.mean([r[m] for r in rows])) for m in METRICS}})
    sensitivity = [{"rrf_k": k, **{m: float(np.mean(v)) for m, v in sweep_scores[k].items()}} for k in rrf_sweep]
    return summary, per_query, timings, sensitivity


def significance(per_query, metric: str):
    """Paired Wilcoxon signed-rank test of Hybrid against each single method."""
    try:
        from scipy.stats import wilcoxon
    except ImportError:
        return []
    by = {}
    for r in per_query:
        by.setdefault(r["method"], {})[r["query_id"]] = r[metric]
    qids = sorted(by["Hybrid (RRF)"])
    out = []
    for other in ("BM25", "Dense"):
        a = [by["Hybrid (RRF)"][q] for q in qids]
        b = [by[other][q] for q in qids]
        if all(x == y for x, y in zip(a, b)):
            p = 1.0
        else:
            p = float(wilcoxon(a, b, zero_method="wilcox").pvalue)
        out.append((f"Hybrid vs {other}", p))
    return out


def sentence_transformer_encoder(model_name: str, max_seq_length: int | None = None):
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(model_name)
    default_length = model.max_seq_length
    if max_seq_length:
        model.max_seq_length = max_seq_length
    print(f"Dense model reads up to {model.max_seq_length} word pieces per text (model default {default_length})")
    return lambda texts: model.encode(
        texts, batch_size=64, normalize_embeddings=True, show_progress_bar=len(texts) > 100,
        convert_to_numpy=True)


def write_csv(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run_name(model: str, max_seq_length: int | None, rrf_k: int) -> str:
    name = model.rsplit("/", 1)[-1]
    if max_seq_length:
        name += f"_len{max_seq_length}"
    if rrf_k != RRF_K:
        name += f"_k{rrf_k}"
    return name


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", default="scifact", help="BEIR dataset name (scifact, nfcorpus, ...)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Sentence-Transformers model for dense retrieval")
    parser.add_argument("--max-seq-length", type=int, default=None,
                        help="Word pieces the dense model reads per text (default: the model's own limit)")
    parser.add_argument("--rrf-k", type=int, default=RRF_K, help="RRF constant for the reported hybrid (default 60)")
    args = parser.parse_args(argv)

    folder = download_beir(args.dataset)
    doc_ids, doc_texts, queries, qrels = load_beir(folder)
    print(f"{args.dataset}: {len(doc_texts)} documents, {len(queries)} test queries")
    print(f"Settings: model={args.model}, candidates={CANDIDATES}, RRF k={args.rrf_k}, cut-off={EVAL_K}")

    encoder = sentence_transformer_encoder(args.model, args.max_seq_length)
    summary, per_query, timings, sensitivity = run(doc_ids, doc_texts, queries, qrels, encoder, rrf_k=args.rrf_k)

    out = RESULTS_DIR / args.dataset / run_name(args.model, args.max_seq_length, args.rrf_k)
    write_csv(out / "summary.csv", summary)
    write_csv(out / "per_query.csv", per_query)
    write_csv(out / "rrf_sensitivity.csv", sensitivity)
    pvalues = significance(per_query, f"nDCG@{EVAL_K}")
    with open(out / "config.json", "w", encoding="utf-8") as f:
        json.dump({"dataset": args.dataset, "documents": len(doc_texts), "queries": len(queries),
                   "model": args.model, "max_seq_length": args.max_seq_length, "candidates": CANDIDATES,
                   "rrf_k": args.rrf_k, "cutoff": EVAL_K, "bm25": "rank_bm25 BM25Okapi (k1=1.5, b=0.75)",
                   "timings_s": {k: round(v, 1) for k, v in timings.items()},
                   "wilcoxon_ndcg": {label: round(p, 4) for label, p in pvalues}}, f, indent=2)

    print("\nMethod            " + "  ".join(f"{m:>10}" for m in METRICS))
    for row in summary:
        print(f"{row['method']:<18}" + "  ".join(f"{row[m]:>10.4f}" for m in METRICS))
    for label, p in pvalues:
        print(f"Wilcoxon {label} (nDCG@{EVAL_K}): p = {p:.4f}")
    print("\nRRF sensitivity (hybrid nDCG@10 for each k):  " +
          "  ".join(f"k={r['rrf_k']}: {r[f'nDCG@{EVAL_K}']:.4f}" for r in sensitivity))
    for label, seconds in timings.items():
        print(f"{label}: {seconds:.1f}")
    print(f"\nSaved results in {out}")


if __name__ == "__main__":
    sys.exit(main())
