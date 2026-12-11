"""Experiment E2: does cross-encoder reranking help or hurt on scientific text?

The hybrid (BM25 + dense, RRF k = 60) ranking from E1 is the starting point.
A cross-encoder rescores the top m candidates (m = 10, 20, 50); candidates below
m keep their hybrid order. Each setting is compared with no reranking.

Usage (from the project-code folder):
    python experiments/rerank_experiment.py
    python experiments/rerank_experiment.py --dataset nfcorpus
    python experiments/rerank_experiment.py --reranker BAAI/bge-reranker-base

Outputs go to experiments/results/<dataset>/e2_rerank_<reranker>/:
    summary.csv     one row per pool size (and the no-rerank baseline)
    per_query.csv   nDCG@10 per query and setting
    config.json     settings, timings and Wilcoxon p-values
"""
import argparse
import json
import sys
import time

import numpy as np

import adaptive_retrieval as ar
import retrieval_baselines as rb

DEFAULT_RERANKER = "cross-encoder/ms-marco-MiniLM-L-6-v2"
POOLS = (10, 20, 50)
K = rb.EVAL_K


def precision_at_k(ranked, relevant, k):
    return sum(1 for d in ranked[:k] if d in relevant) / k


METRICS = {"nDCG@10": lambda r, rel: rb.ndcg_at_k(r, rel, K),
           "Recall@10": lambda r, rel: rb.recall_at_k(r, rel, K),
           "MRR@10": lambda r, rel: rb.mrr_at_k(r, rel, K),
           "P@5": lambda r, rel: precision_at_k(r, rel, 5)}


def rerank(hybrid: list[int], scores: dict[int, float], pool: int) -> list[int]:
    """Reorder the first `pool` candidates by cross-encoder score; keep the rest in hybrid order."""
    head = sorted(hybrid[:pool], key=lambda i: (-scores[i], hybrid.index(i)))
    return head + hybrid[pool:]


def run(doc_ids, doc_texts, queries, qrels, retrieval, score_pairs, pools=POOLS):
    """score_pairs: callable(list[(query, text)]) -> list[float] (higher = more relevant)."""
    settings = ["No rerank (hybrid)"] + [f"Rerank top {m}" for m in pools]
    per_query, seconds = [], 0.0
    for qid, text in queries.items():
        b, d, _, _ = retrieval.query(text)
        hybrid = rb.rrf_fuse([b, d])
        top = hybrid[:max(pools)]
        start = time.perf_counter()
        ce = score_pairs([(text, doc_texts[i]) for i in top])
        seconds += time.perf_counter() - start
        scores = dict(zip(top, (float(x) for x in ce)))
        rankings = {"No rerank (hybrid)": hybrid, **{f"Rerank top {m}": rerank(hybrid, scores, m) for m in pools}}
        for name in settings:
            ranked = [doc_ids[i] for i in rankings[name]]
            per_query.append({"query_id": qid, "setting": name,
                              **{m: fn(ranked, qrels[qid]) for m, fn in METRICS.items()}})
    summary = []
    base = [r["nDCG@10"] for r in per_query if r["setting"] == settings[0]]
    for name in settings:
        rows = [r for r in per_query if r["setting"] == name]
        nd = [r["nDCG@10"] for r in rows]
        summary.append({"setting": name, **{m: float(np.mean([r[m] for r in rows])) for m in METRICS},
                        "p_nDCG_vs_no_rerank": None if name == settings[0] else ar.wilcoxon_p(nd, base)})
    return summary, per_query, seconds / max(1, len(queries))


def cross_encoder_scorer(model_name: str):
    from sentence_transformers import CrossEncoder
    model = CrossEncoder(model_name, max_length=512)

    def score(pairs):
        out = np.asarray(model.predict(pairs, batch_size=32, show_progress_bar=False))
        return out[:, -1] if out.ndim == 2 else out  # single relevance score per pair
    return score


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", default="scifact")
    parser.add_argument("--model", default=rb.DEFAULT_MODEL, help="dense retriever (as in E1)")
    parser.add_argument("--reranker", default=DEFAULT_RERANKER)
    args = parser.parse_args(argv)

    folder = rb.download_beir(args.dataset)
    doc_ids, doc_texts, queries, qrels = rb.load_beir(folder)
    print(f"{args.dataset}: {len(doc_texts)} documents, {len(queries)} test queries; reranker = {args.reranker}")
    encode = rb.sentence_transformer_encoder(args.model)
    retrieval = ar.Retrieval(doc_texts, encode, ar.cached_encoder_vectors(args.dataset, args.model, doc_texts, encode))
    summary, per_query, sec_per_query = run(doc_ids, doc_texts, queries, qrels, retrieval,
                                            cross_encoder_scorer(args.reranker))

    out = rb.RESULTS_DIR / args.dataset / f"e2_rerank_{args.reranker.rsplit('/', 1)[-1]}"
    rb.write_csv(out / "summary.csv", summary)
    rb.write_csv(out / "per_query.csv", per_query)
    with open(out / "config.json", "w", encoding="utf-8") as f:
        json.dump({"dataset": args.dataset, "dense_model": args.model, "reranker": args.reranker,
                   "pools": list(POOLS), "rrf_k": rb.RRF_K, "max_length": 512,
                   "rerank_seconds_per_query_top50": round(sec_per_query, 3)}, f, indent=2)

    print(f"\n{'Setting':<22}" + "".join(f"{m:>11}" for m in METRICS) + f"{'p vs none':>12}")
    for row in summary:
        p = row["p_nDCG_vs_no_rerank"]
        print(f"{row['setting']:<22}" + "".join(f"{row[m]:>11.4f}" for m in METRICS) + ("" if p is None else f"{p:>12.4f}"))
    print(f"\nReranking cost: {sec_per_query:.2f} s per query for 50 candidates (CPU)")
    print(f"Saved results in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
