"""Checks of the experiment code that need no download (python -m pytest experiments)."""
import math

import numpy as np

import retrieval_baselines as rb


def test_rrf_matches_hand_calculation():
    # Same toy example as the methodology: passages A=0, B=1, C=2, D=3
    bm25 = [0, 1, 2]
    dense = [1, 3, 0]
    assert rb.rrf_fuse([bm25, dense]) == [1, 0, 3, 2]  # B, A, D, C


def test_metrics_match_hand_calculation():
    relevant = {"B": 1, "D": 1}
    hybrid = ["B", "A", "D"]
    bm25 = ["A", "B", "C"]
    assert rb.recall_at_k(hybrid, relevant, 3) == 1.0
    assert rb.recall_at_k(bm25, relevant, 3) == 0.5
    assert rb.mrr_at_k(hybrid, relevant, 3) == 1.0
    assert rb.mrr_at_k(bm25, relevant, 3) == 0.5
    assert math.isclose(rb.ndcg_at_k(hybrid, relevant, 3), 1.5 / (1 + 1 / math.log2(3)))
    assert round(rb.ndcg_at_k(bm25, relevant, 3), 2) == 0.39
    assert rb.mrr_at_k(["X"], relevant, 1) == 0.0


def test_end_to_end_on_tiny_corpus(tmp_path):
    docs = ["dense passage retrieval with bert encoders",
            "bm25 keyword ranking function",
            "citation verification of claims",
            "cooking pasta at home"]
    ids = ["d0", "d1", "d2", "d3"]
    queries = {"q1": "keyword ranking bm25", "q2": "verify citation claims"}
    qrels = {"q1": {"d1": 1}, "q2": {"d2": 1}}

    vocab = sorted({w for t in docs for w in rb.tokenize(t)})

    def encode(texts):  # bag-of-words stand-in for a neural encoder
        m = np.array([[t.count(w) for w in vocab] for t in texts], dtype=float) + 1e-9
        return m / np.linalg.norm(m, axis=1, keepdims=True)

    summary, per_query, _, sensitivity = rb.run(ids, docs, queries, qrels, encode)
    assert [r["method"] for r in summary] == ["BM25", "Dense", "Hybrid (RRF)"]
    assert len(per_query) == 6 and per_query[0]["query"] == "keyword ranking bm25"
    assert all(r["Recall@10"] == 1.0 for r in summary)
    assert [r["rrf_k"] for r in sensitivity] == [10, 30, 60, 100]
    rb.write_csv(tmp_path / "s.csv", summary)
    assert (tmp_path / "s.csv").read_text().startswith("method,")


def test_load_beir_format(tmp_path):
    (tmp_path / "qrels").mkdir()
    (tmp_path / "corpus.jsonl").write_text('{"_id": "1", "title": "T", "text": "body"}\n')
    (tmp_path / "queries.jsonl").write_text('{"_id": "q", "text": "question"}\n{"_id": "z", "text": "no labels"}\n')
    (tmp_path / "qrels" / "test.tsv").write_text("query-id\tcorpus-id\tscore\nq\t1\t1\n")
    ids, texts, queries, qrels = rb.load_beir(tmp_path)
    assert ids == ["1"] and texts == ["T. body"]
    assert queries == {"q": "question"} and qrels == {"q": {"1": 1}}


def test_run_names_keep_settings_apart():
    assert rb.run_name("sentence-transformers/all-MiniLM-L6-v2", None, 60) == "all-MiniLM-L6-v2"
    assert rb.run_name("sentence-transformers/all-MiniLM-L6-v2", 512, 60) == "all-MiniLM-L6-v2_len512"
    assert rb.run_name("BAAI/bge-small-en-v1.5", None, 30) == "bge-small-en-v1.5_k30"


def test_per_query_analysis(tmp_path):
    import csv
    import analyze_per_query as ap
    rows = []
    for qid, text, bm, de, hy in [("1", "gene BRCA1 claim", 1.0, 0.0, 1.0), ("2", "paraphrased claim", 0.0, 1.0, 1.0),
                                  ("3", "tie claim", 0.5, 0.5, 0.5)]:
        for method, v in (("BM25", bm), ("Dense", de), ("Hybrid (RRF)", hy)):
            rows.append({"query_id": qid, "query": text, "method": method, "nDCG@10": v})
    with open(tmp_path / "per_query.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    assert ap.main([str(tmp_path)]) == 0
    text = (tmp_path / "win_tie_loss.csv").read_text()
    assert "BM25 vs Dense,1,1,1,3" in text
    assert "gene BRCA1 claim" in (tmp_path / "examples.csv").read_text()


def _tiny_world():
    import random
    rng = random.Random(1)
    topics = ["gene", "protein", "cancer", "diet", "vitamin", "heart", "brain", "virus", "insulin", "sleep"]
    docs, ids = [], []
    for i in range(60):
        t1, t2 = rng.sample(topics, 2)
        docs.append(f"{t1} {t2} study {rng.choice(['effect', 'risk', 'trial'])} XR{i % 7}")
        ids.append(f"d{i}")
    vocab = sorted(set(w for t in docs for w in rb.tokenize(t)))

    def encode(texts):
        m = np.array([[t.lower().count(w) for w in vocab] for t in texts], dtype=float) + 1e-6
        return m / np.linalg.norm(m, axis=1, keepdims=True)

    def queries(n, offset):
        q, qr = {}, {}
        for j in range(n):
            i = (j * 7 + offset) % 60
            words = rb.tokenize(docs[i])
            q[f"q{offset}_{j}"] = " ".join(words[:2]) + (f" XR{i % 7}" if j % 2 else " findings")
            qr[f"q{offset}_{j}"] = {ids[i]: 1}
        return q, qr
    return ids, docs, encode, queries


def test_adaptive_pipeline_end_to_end():
    import adaptive_retrieval as ar
    ids, docs, encode, queries = _tiny_world()
    r = ar.Retrieval(docs, encode)
    train_q, train_qr = queries(40, 0)
    test_q, test_qr = queries(20, 3)
    train_rows = ar.build_rows(r, ids, train_q, train_qr)
    test_rows = ar.build_rows(r, ids, test_q, test_qr)
    assert set(ar.FEATURES) <= set(train_rows[0])
    for row in train_rows:  # label is a method with the best score; ties go to Hybrid
        best = max(row[f"ndcg_{m}"] for m in ar.METHODS)
        assert row[f"ndcg_{row['label']}"] == best
        if row["ndcg_Hybrid"] == best:
            assert row["label"] == "Hybrid"
    summary, choices, diag, importance = ar.evaluate(train_rows, test_rows)
    names = [s["strategy"] for s in summary]
    assert names[:3] == ["Always BM25", "Always Dense", "Always Hybrid"] and names[-1].startswith("Oracle")
    oracle = summary[-1]["nDCG@10"]
    assert all(s["nDCG@10"] <= oracle + 1e-12 for s in summary)  # nothing beats the oracle
    assert set(choices) == {"Logistic regression", "Random forest"}
    assert all(len(v) == len(test_rows) for v in choices.values())


def test_features_capture_query_properties():
    import adaptive_retrieval as ar
    ids, docs, encode, _ = _tiny_world()
    r = ar.Retrieval(docs, encode)
    b, d, bs, ds = r.query("gene protein XR3 BRCA1")
    f = ar.query_features("gene protein XR3 BRCA1", r, b, d, bs, ds)
    assert f["has_digit"] == 1 and f["n_acronyms"] == 2
    assert f["frac_unknown_terms"] > 0  # "brca1" is not in the corpus
    assert 0 <= f["overlap_top10"] <= 1 and f["bm25_top1"] >= 0


def test_rerank_reorders_only_the_pool():
    import rerank_experiment as re_
    hybrid = [5, 4, 3, 2, 1, 0]
    scores = {5: 0.1, 4: 0.9, 3: 0.5, 2: 0.99, 1: 0.0, 0: 0.0}
    assert re_.rerank(hybrid, scores, 3) == [4, 3, 5, 2, 1, 0]
    assert re_.rerank(hybrid, scores, 6)[:2] == [2, 4]
    assert re_.precision_at_k(["a", "b", "c", "d", "e"], {"a": 1, "e": 1}, 5) == 0.4


def test_rerank_run_with_a_perfect_scorer():
    import adaptive_retrieval as ar
    import rerank_experiment as re_
    ids, docs, encode, queries = _tiny_world()
    r = ar.Retrieval(docs, encode)
    q, qr = queries(15, 3)
    relevant_text = {docs[ids.index(next(iter(qr[k])))] for k in qr}
    perfect = lambda pairs: [1.0 if text in relevant_text and any(
        docs[ids.index(next(iter(qr[k])))] == text and q[k] == query for k in qr) else 0.0 for query, text in pairs]
    summary, per_query, _ = re_.run(ids, docs, q, qr, r, perfect, pools=(10, 20))
    by = {s["setting"]: s for s in summary}
    assert by["Rerank top 20"]["nDCG@10"] >= by["No rerank (hybrid)"]["nDCG@10"]
    assert by["Rerank top 20"]["MRR@10"] == 1.0  # the relevant document is in the top 20 and goes first
    assert len(per_query) == 15 * 3


def _fake_scifact(folder):
    import json
    folder.mkdir(parents=True, exist_ok=True)
    corpus = [{"doc_id": 1, "title": "Vitamin D", "abstract": ["Vitamin D lowers fracture risk.", "Trials were large."]},
              {"doc_id": 2, "title": "Coffee", "abstract": ["Coffee does not raise blood pressure.", "Cohort study."]},
              {"doc_id": 3, "title": "Sleep", "abstract": ["Sleep was measured.", "No outcomes were reported."]}]
    claims = [{"id": 1, "claim": "Vitamin D lowers fracture risk.", "evidence": {"1": [{"sentences": [0], "label": "SUPPORT"}]}, "cited_doc_ids": [1]},
              {"id": 2, "claim": "Coffee raises blood pressure.", "evidence": {"2": [{"sentences": [0], "label": "CONTRADICT"}]}, "cited_doc_ids": [2]},
              {"id": 3, "claim": "Sleep improves memory.", "evidence": {}, "cited_doc_ids": [3]}]
    for name, rows in (("corpus.jsonl", corpus), ("claims_train.jsonl", claims), ("claims_dev.jsonl", claims)):
        (folder / name).write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def test_verifier_data_and_metrics(tmp_path):
    import verify_claims as vc
    _fake_scifact(tmp_path)
    pairs = vc.load_pairs(tmp_path, "dev")
    assert [p["label"] for p in pairs] == ["SUPPORT", "CONTRADICT", "NEI"]
    s = vc.scores(["SUPPORT", "CONTRADICT", "NEI"], ["SUPPORT", "NEI", "NEI"])
    assert round(s["accuracy"], 3) == 0.667 and s["F1_Contradicted"] == 0.0
    probs = vc.to_probs([[2.0, 0.0, 0.0]])  # logits -> probabilities
    assert abs(probs.sum() - 1) < 1e-9 and probs[0][0] > probs[0][1]
    assert vc.nli_label(0.1, 0.8, 0.1) == "SUPPORT" and vc.nli_label(0.7, 0.2, 0.1) == "CONTRADICT"


def test_verifier_end_to_end(tmp_path):
    import verify_claims as vc
    _fake_scifact(tmp_path)
    train, dev = vc.load_pairs(tmp_path, "train"), vc.load_pairs(tmp_path, "dev")

    def fake_nli(pairs):  # order: contradiction, entailment, neutral
        out = []
        for premise, claim in pairs:
            if premise.startswith("Vitamin D lowers") or (premise.startswith("Vitamin D.") is False and "lowers fracture" in premise):
                out.append([0.05, 0.9, 0.05])
            elif "does not raise" in premise:
                out.append([0.9, 0.05, 0.05])
            else:
                out.append([0.1, 0.1, 0.8])
        return out

    vocab = ["vitamin", "fracture", "coffee", "pressure", "sleep", "memory"]

    def encode(texts):
        m = np.array([[t.lower().count(w) + 1e-6 for w in vocab] for t in texts])
        return m / np.linalg.norm(m, axis=1, keepdims=True)

    results, preds, threshold = vc.evaluate(train, dev, encode, fake_nli)
    by = {r["verifier"]: r for r in results}
    assert by["NLI, best sentence"]["accuracy"] == 1.0
    assert "CONTRADICT" not in preds["Similarity threshold"]  # the baseline cannot detect contradiction
    assert any(r["verifier"].startswith("Majority class") for r in results)
