"""Per-query error analysis for a finished run of retrieval_baselines.py.

Shows how often each method wins, ties or loses against another on nDCG@10,
and lists the claims where the difference is largest (real examples for the paper).

Usage (from the project-code folder):
    python experiments/analyze_per_query.py experiments/results/scifact/all-MiniLM-L6-v2
    python experiments/analyze_per_query.py experiments/results/scifact      (older runs saved there)
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
METRIC = "nDCG@10"
PAIRS = [("BM25", "Dense"), ("Hybrid (RRF)", "BM25"), ("Hybrid (RRF)", "Dense")]


def load(run_dir: Path):
    scores, texts = {}, {}
    with open(run_dir / "per_query.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            scores.setdefault(row["method"], {})[row["query_id"]] = float(row[METRIC])
            if row.get("query"):
                texts[row["query_id"]] = row["query"]
    if not texts:  # runs saved before the query column existed: read the dataset's queries
        dataset = run_dir.name if (HERE / "data" / run_dir.name).exists() else run_dir.parent.name
        path = HERE / "data" / dataset / "queries.jsonl"
        if path.exists():
            with open(path, encoding="utf-8") as f:
                for line in f:
                    q = json.loads(line)
                    texts[str(q["_id"])] = q["text"]
    return scores, texts


def compare(scores, a: str, b: str):
    qids = sorted(scores[a])
    diffs = [(scores[a][q] - scores[b][q], q) for q in qids]
    wins = sum(d > 1e-9 for d, _ in diffs)
    losses = sum(d < -1e-9 for d, _ in diffs)
    return {"pair": f"{a} vs {b}", "wins": wins, "ties": len(diffs) - wins - losses, "losses": losses,
            "queries": len(diffs)}, sorted(diffs)


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print(__doc__)
        return 1
    run_dir = Path(argv[0])
    scores, texts = load(run_dir)

    rows = []
    print(f"Per-query comparison on {METRIC} ({run_dir})\n")
    print(f"{'Comparison':<26}{'wins':>6}{'ties':>6}{'losses':>8}")
    for a, b in PAIRS:
        stats, diffs = compare(scores, a, b)
        rows.append(stats)
        print(f"{stats['pair']:<26}{stats['wins']:>6}{stats['ties']:>6}{stats['losses']:>8}")

    _, diffs = compare(scores, "BM25", "Dense")
    examples = []
    print("\nClaims where BM25 beat Dense by the most:")
    for d, q in reversed(diffs[-5:]):
        if d > 0:
            print(f"  +{d:.2f}  {texts.get(q, q)}")
            examples.append({"winner": "BM25", "difference": round(d, 4), "query_id": q, "query": texts.get(q, "")})
    print("\nClaims where Dense beat BM25 by the most:")
    for d, q in diffs[:5]:
        if d < 0:
            print(f"  +{-d:.2f}  {texts.get(q, q)}")
            examples.append({"winner": "Dense", "difference": round(-d, 4), "query_id": q, "query": texts.get(q, "")})

    for name, data in (("win_tie_loss.csv", rows), ("examples.csv", examples)):
        if data:
            with open(run_dir / name, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(data[0]))
                writer.writeheader()
                writer.writerows(data)
    print(f"\nSaved win_tie_loss.csv and examples.csv in {run_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
