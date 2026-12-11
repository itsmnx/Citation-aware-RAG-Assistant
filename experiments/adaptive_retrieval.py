"""Experiment E5: can a small classifier choose the best retriever for each query?

For every query we run BM25, dense retrieval and hybrid RRF (same settings as
E1), and label the query with the method that scores the highest nDCG@10.
A classifier learns to predict that label from features of the query and of
the two retrievers' score lists. It is trained on the dataset's TRAIN split and
evaluated on the TEST split, so no test query is used for training.

The chosen method's nDCG@10 is compared with always-BM25, always-dense,
always-hybrid and an oracle that always picks the best method (upper bound).

Usage (from the project-code folder):
    python experiments/adaptive_retrieval.py
    python experiments/adaptive_retrieval.py --dataset nfcorpus

Outputs go to experiments/results/<dataset>/e5_adaptive/:
    summary.csv             nDCG@10 per strategy on the test split (the table for the paper)
    per_query_test.csv      method scores, label and each classifier's choice per test query
    feature_importance.csv  random-forest importance and logistic-regression weights
    features_train.csv / features_test.csv
    config.json             settings, class counts, cross-validation and test accuracy
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

import retrieval_baselines as rb

HERE = Path(__file__).resolve().parent
METHODS = ("BM25", "Dense", "Hybrid")
TIE_ORDER = ("Hybrid", "BM25", "Dense")  # on a tie, prefer the default (hybrid)
SEED = 0
FEATURES = [
    # before retrieval: properties of the query text
    "n_terms", "mean_idf", "max_idf", "frac_rare_terms", "frac_unknown_terms", "has_digit", "n_acronyms",
    # after retrieval: shape of each retriever's score list and their agreement
    "bm25_top1", "bm25_gap", "bm25_top1_vs_mean10", "dense_top1", "dense_gap", "dense_top1_vs_mean10",
    "overlap_top10", "bm25_top1_in_dense_top10", "dense_top1_in_bm25_top10",
]


# ------------------------------------------------------------------ retrieval
class Retrieval:
    """Indexes a corpus once; returns rankings and scores for any query."""

    def __init__(self, doc_texts, encode, doc_vecs=None):
        from rank_bm25 import BM25Okapi
        self.tokens = [rb.tokenize(t) for t in doc_texts]
        self.bm25 = BM25Okapi(self.tokens)
        self.encode = encode
        self.doc_vecs = doc_vecs if doc_vecs is not None else np.asarray(encode(doc_texts))
        idf_values = np.array(list(self.bm25.idf.values())) if self.bm25.idf else np.zeros(1)
        self.rare_idf = float(np.percentile(idf_values, 75))  # "rare" = top quarter of corpus IDF

    def query(self, text: str):
        bm25_scores = np.asarray(self.bm25.get_scores(rb.tokenize(text)))
        dense_scores = self.doc_vecs @ np.asarray(self.encode([text]))[0]
        b = list(np.argsort(-bm25_scores, kind="stable")[:rb.CANDIDATES])
        d = list(np.argsort(-dense_scores, kind="stable")[:rb.CANDIDATES])
        return b, d, bm25_scores, dense_scores


def query_features(text: str, r: Retrieval, b, d, bm25_scores, dense_scores) -> dict:
    terms = rb.tokenize(text)
    idfs = [r.bm25.idf[t] for t in terms if t in r.bm25.idf]
    words = text.split()

    def shape(scores, ranking):
        top = [float(scores[i]) for i in ranking[:10]]
        mean10 = sum(top) / len(top) if top else 0.0
        return top[0] if top else 0.0, (top[0] - top[1]) if len(top) > 1 else 0.0, (top[0] / mean10) if mean10 else 0.0

    b1, bgap, bratio = shape(bm25_scores, b)
    d1, dgap, dratio = shape(dense_scores, d)
    b10, d10 = set(b[:10]), set(d[:10])
    return {
        "n_terms": len(terms),
        "mean_idf": float(np.mean(idfs)) if idfs else 0.0,
        "max_idf": float(max(idfs)) if idfs else 0.0,
        "frac_rare_terms": (sum(v >= r.rare_idf for v in idfs) / len(terms)) if terms else 0.0,
        "frac_unknown_terms": (sum(t not in r.bm25.idf for t in terms) / len(terms)) if terms else 0.0,
        "has_digit": int(any(ch.isdigit() for ch in text)),
        "n_acronyms": sum(1 for w in words if sum(ch.isupper() for ch in w) >= 2),
        "bm25_top1": b1, "bm25_gap": bgap, "bm25_top1_vs_mean10": bratio,
        "dense_top1": d1, "dense_gap": dgap, "dense_top1_vs_mean10": dratio,
        "overlap_top10": len(b10 & d10) / len(b10 | d10) if (b10 | d10) else 0.0,
        "bm25_top1_in_dense_top10": int(bool(b) and b[0] in d10),
        "dense_top1_in_bm25_top10": int(bool(d) and d[0] in b10),
    }


def build_rows(r: Retrieval, doc_ids, queries, qrels, rrf_k=rb.RRF_K) -> list[dict]:
    rows = []
    for qid, text in queries.items():
        b, d, bs, ds = r.query(text)
        h = rb.rrf_fuse([b, d], k=rrf_k)
        ndcg = {m: rb.ndcg_at_k([doc_ids[i] for i in ranking], qrels[qid], rb.EVAL_K)
                for m, ranking in (("BM25", b), ("Dense", d), ("Hybrid", h))}
        best = max(ndcg.values())
        label = next(m for m in TIE_ORDER if math.isclose(ndcg[m], best, abs_tol=1e-12))
        rows.append({"query_id": qid, "query": text, **query_features(text, r, b, d, bs, ds),
                     **{f"ndcg_{m}": ndcg[m] for m in METHODS}, "label": label})
    return rows


# ------------------------------------------------------------------ learning
def make_models():
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return {
        "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED)),
        "Random forest": RandomForestClassifier(n_estimators=300, min_samples_leaf=3, class_weight="balanced", random_state=SEED),
    }


def matrix(rows):
    return np.array([[float(row[f]) for f in FEATURES] for row in rows]), np.array([row["label"] for row in rows])


def chosen_ndcg(rows, choices):
    return [row[f"ndcg_{c}"] for row, c in zip(rows, choices)]


def wilcoxon_p(a, b):
    try:
        from scipy.stats import wilcoxon
    except ImportError:
        return None
    if all(math.isclose(x, y) for x, y in zip(a, b)):
        return 1.0
    return float(wilcoxon(a, b, zero_method="wilcox").pvalue)


def evaluate(train_rows, test_rows, cv_folds=5):
    """Fit each classifier on train rows; return summary rows, per-query choices and diagnostics."""
    from sklearn.metrics import accuracy_score, confusion_matrix
    from sklearn.model_selection import StratifiedKFold, cross_val_score

    X_train, y_train = matrix(train_rows)
    X_test, y_test = matrix(test_rows)
    hybrid = [row["ndcg_Hybrid"] for row in test_rows]

    summary = []
    for m in METHODS:
        scores = [row[f"ndcg_{m}"] for row in test_rows]
        summary.append({"strategy": f"Always {m}", "nDCG@10": float(np.mean(scores)),
                        "p_vs_always_hybrid": None if m == "Hybrid" else wilcoxon_p(scores, hybrid)})

    diagnostics, choices, importance = {}, {}, []
    classes = sorted(set(y_train))
    folds = min(cv_folds, min(int((y_train == c).sum()) for c in classes)) if len(classes) > 1 else 0
    for name, model in make_models().items():
        if len(classes) < 2:
            pred = np.array([classes[0]] * len(test_rows))
            cv = None
        else:
            cv = cross_val_score(model, X_train, y_train, cv=StratifiedKFold(folds, shuffle=True, random_state=SEED)) if folds >= 2 else None
            model.fit(X_train, y_train)
            pred = model.predict(X_test)
        choices[name] = list(pred)
        scores = chosen_ndcg(test_rows, pred)
        summary.append({"strategy": f"Classifier: {name}", "nDCG@10": float(np.mean(scores)),
                        "p_vs_always_hybrid": wilcoxon_p(scores, hybrid)})
        diagnostics[name] = {
            "cv_accuracy_train": None if cv is None else round(float(np.mean(cv)), 4),
            "test_accuracy": round(float(accuracy_score(y_test, pred)), 4),
            "confusion_matrix_test": {"labels": list(METHODS),
                                      "rows_true_cols_predicted": confusion_matrix(y_test, pred, labels=list(METHODS)).tolist()},
            "choices_on_test": {m: int((pred == m).sum()) for m in METHODS},
        }
        if len(classes) >= 2:
            if name == "Random forest":
                for f, v in zip(FEATURES, model.feature_importances_):
                    importance.append({"model": name, "class": "all", "feature": f, "value": round(float(v), 5)})
            else:
                lr = model[-1]
                for ci, cls in enumerate(lr.classes_):
                    coef = lr.coef_[ci] if lr.coef_.shape[0] > 1 else (lr.coef_[0] if ci == 1 else -lr.coef_[0])
                    for f, v in zip(FEATURES, coef):
                        importance.append({"model": name, "class": cls, "feature": f, "value": round(float(v), 5)})

    oracle = [max(row[f"ndcg_{m}"] for m in METHODS) for row in test_rows]
    summary.append({"strategy": "Oracle (best method per query)", "nDCG@10": float(np.mean(oracle)),
                    "p_vs_always_hybrid": wilcoxon_p(oracle, hybrid)})
    return summary, choices, diagnostics, importance


# ------------------------------------------------------------------ main
def cached_encoder_vectors(dataset: str, model_name: str, doc_texts, encode) -> np.ndarray:
    """Corpus embeddings are cached in experiments/data/<dataset>/ so later runs skip the slow step."""
    path = rb.DATA_DIR / dataset / f"embeddings_{model_name.rsplit('/', 1)[-1]}.npy"
    if path.exists():
        vecs = np.load(path)
        if vecs.shape[0] == len(doc_texts):
            print(f"Using cached corpus embeddings: {path.name}")
            return vecs
    vecs = np.asarray(encode(doc_texts))
    np.save(path, vecs)
    return vecs


def write_csv(path: Path, rows: list[dict]):
    if rows:
        rb.write_csv(path, rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", default="scifact")
    parser.add_argument("--model", default=rb.DEFAULT_MODEL)
    args = parser.parse_args(argv)

    folder = rb.download_beir(args.dataset)
    if not (folder / "qrels" / "train.tsv").exists():
        print(f"{args.dataset} has no train split (qrels/train.tsv); E5 needs one. Try --dataset scifact or nfcorpus.")
        return 1
    doc_ids, doc_texts, train_q, train_qrels = rb.load_beir(folder, split="train")
    _, _, test_q, test_qrels = rb.load_beir(folder, split="test")
    print(f"{args.dataset}: {len(doc_texts)} documents, {len(train_q)} train queries, {len(test_q)} test queries")

    encode = rb.sentence_transformer_encoder(args.model)
    r = Retrieval(doc_texts, encode, cached_encoder_vectors(args.dataset, args.model, doc_texts, encode))
    print("Running the three retrievers on train and test queries ...")
    train_rows = build_rows(r, doc_ids, train_q, train_qrels)
    test_rows = build_rows(r, doc_ids, test_q, test_qrels)

    summary, choices, diagnostics, importance = evaluate(train_rows, test_rows)

    out = rb.RESULTS_DIR / args.dataset / "e5_adaptive"
    write_csv(out / "summary.csv", summary)
    write_csv(out / "features_train.csv", train_rows)
    write_csv(out / "features_test.csv", test_rows)
    write_csv(out / "feature_importance.csv", importance)
    per_query = [{"query_id": row["query_id"], "query": row["query"], "label": row["label"],
                  **{f"ndcg_{m}": round(row[f"ndcg_{m}"], 4) for m in METHODS},
                  **{f"choice_{n.split()[0].lower()}": choices[n][i] for n in choices}}
                 for i, row in enumerate(test_rows)]
    write_csv(out / "per_query_test.csv", per_query)
    labels = lambda rows: {m: sum(row["label"] == m for row in rows) for m in METHODS}
    config = {"dataset": args.dataset, "model": args.model, "candidates": rb.CANDIDATES, "rrf_k": rb.RRF_K,
              "cutoff": rb.EVAL_K, "tie_break": list(TIE_ORDER), "seed": SEED, "features": FEATURES,
              "train_queries": len(train_rows), "test_queries": len(test_rows),
              "train_labels": labels(train_rows), "test_labels": labels(test_rows), "classifiers": diagnostics}
    with open(out / "config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)

    print(f"\nBest-method labels (ties go to Hybrid)  train: {config['train_labels']}  test: {config['test_labels']}")
    print(f"\n{'Strategy (test split)':<40}{'nDCG@10':>9}{'p vs hybrid':>14}")
    for row in summary:
        p = row["p_vs_always_hybrid"]
        print(f"{row['strategy']:<40}{row['nDCG@10']:>9.4f}{'' if p is None else f'{p:>14.4f}'}")
    for name, d in diagnostics.items():
        print(f"\n{name}: cross-validation accuracy on train = {d['cv_accuracy_train']}, "
              f"test accuracy = {d['test_accuracy']}, choices on test = {d['choices_on_test']}")
    rf = sorted((x for x in importance if x["model"] == "Random forest"), key=lambda x: -x["value"])[:5]
    if rf:
        print("\nMost useful features (random forest): " + ", ".join(f"{x['feature']} ({x['value']:.3f})" for x in rf))
    print(f"\nSaved results in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
