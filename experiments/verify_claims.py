"""Experiment E3: how accurately can an automatic verifier judge whether an
abstract supports or contradicts a scientific claim?

Data: the original SciFact release (Wadden et al., 2020). Its train and dev
claims carry expert labels; the test labels are hidden, so verifiers are
evaluated on the DEV split. Each (claim, cited abstract) pair has a gold label:
SUPPORT, CONTRADICT, or NEI (the cited abstract holds no evidence), which map to
this project's Supported / Contradicted / Unsupported.

Verifiers compared:
  1. Similarity threshold: cosine(claim, abstract) with the E1 embedding model;
     Supported if above a threshold chosen on the TRAIN split, else Unsupported.
     It cannot detect contradiction (a deliberate simple baseline).
  2. NLI, whole abstract: an NLI cross-encoder (DeBERTa-v3, trained on SNLI and
     MultiNLI) reads the claim against the whole abstract.
  3. NLI, best sentence: the same model reads the claim against every abstract
     sentence; the strongest entailment or contradiction decides.
Both NLI verifiers are zero-shot: nothing is tuned on SciFact.

Usage (from the project-code folder):
    python experiments/verify_claims.py
Outputs go to experiments/results/scifact/e3_verifier/.
"""
import argparse
import io
import json
import sys
import tarfile
import urllib.request

import numpy as np

import retrieval_baselines as rb

DATA_URL = "https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz"
LABELS = ("SUPPORT", "CONTRADICT", "NEI")
NAMES = {"SUPPORT": "Supported", "CONTRADICT": "Contradicted", "NEI": "Unsupported"}
NLI_MODEL = "cross-encoder/nli-deberta-v3-base"
NLI_ORDER = ("contradiction", "entailment", "neutral")  # output order documented on the model card
SEED = 0


# ------------------------------------------------------------------ data
def download_scifact_claims():
    target = rb.DATA_DIR / "scifact_claims"
    if (target / "claims_dev.jsonl").exists():
        return target
    target.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {DATA_URL} ...")
    with urllib.request.urlopen(DATA_URL, timeout=180) as response:
        archive = tarfile.open(fileobj=io.BytesIO(response.read()), mode="r:gz")
    for member in archive.getmembers():
        name = member.name.rsplit("/", 1)[-1]
        if member.isfile() and name in ("corpus.jsonl", "claims_train.jsonl", "claims_dev.jsonl"):
            (target / name).write_bytes(archive.extractfile(member).read())
    return target


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_pairs(folder, split: str) -> list[dict]:
    """One row per (claim, cited abstract) with its gold label."""
    corpus = {str(d["doc_id"]): d for d in read_jsonl(folder / "corpus.jsonl")}
    pairs = []
    for claim in read_jsonl(folder / f"claims_{split}.jsonl"):
        evidence = {str(k): v for k, v in (claim.get("evidence") or {}).items()}
        for doc_id in claim.get("cited_doc_ids", []):
            doc = corpus.get(str(doc_id))
            if doc is None:
                continue
            sets = evidence.get(str(doc_id))
            label = sets[0]["label"] if sets else "NEI"
            pairs.append({"claim_id": claim["id"], "claim": claim["claim"], "doc_id": str(doc_id),
                          "title": doc.get("title", ""), "sentences": list(doc["abstract"]), "label": label})
    return pairs


# ------------------------------------------------------------------ metrics
def scores(gold, pred) -> dict:
    out = {"accuracy": float(np.mean([g == p for g, p in zip(gold, pred)]))}
    f1s = []
    for lab in LABELS:
        tp = sum(g == lab and p == lab for g, p in zip(gold, pred))
        fp = sum(g != lab and p == lab for g, p in zip(gold, pred))
        fn = sum(g == lab and p != lab for g, p in zip(gold, pred))
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[f"F1_{NAMES[lab]}"] = f1
        f1s.append(f1)
    out["macro_F1"] = float(np.mean(f1s))
    return out


def bootstrap_ci(gold, pred, metric="macro_F1", n=1000):
    rng = np.random.default_rng(SEED)
    idx = np.arange(len(gold))
    vals = []
    for _ in range(n):
        s = rng.choice(idx, size=len(idx), replace=True)
        vals.append(scores([gold[i] for i in s], [pred[i] for i in s])[metric])
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def confusion(gold, pred):
    return [[sum(g == a and p == b for g, p in zip(gold, pred)) for b in LABELS] for a in LABELS]


# ------------------------------------------------------------------ verifiers
def text_of(pair):
    return f"{pair['title']}. " + " ".join(pair["sentences"])


def similarity_verifier(train, test, encode):
    """Threshold on cosine similarity, chosen on train to maximise macro-F1. Returns (predictions, threshold)."""
    def sims(pairs):
        a = np.asarray(encode([p["claim"] for p in pairs]))
        b = np.asarray(encode([text_of(p) for p in pairs]))
        return (a * b).sum(axis=1)
    s_train, s_test = sims(train), sims(test)
    gold_train = [p["label"] for p in train]
    best_t, best_f1 = 0.5, -1.0
    for t in np.unique(np.round(s_train, 3)):
        f1 = scores(gold_train, ["SUPPORT" if s >= t else "NEI" for s in s_train])["macro_F1"]
        if f1 > best_f1:
            best_t, best_f1 = float(t), f1
    return ["SUPPORT" if s >= best_t else "NEI" for s in s_test], best_t


def to_probs(raw):
    raw = np.asarray(raw, dtype=float)
    if raw.ndim == 1:
        raw = raw[None, :]
    if np.all(raw >= 0) and np.allclose(raw.sum(axis=1), 1, atol=1e-3):
        return raw
    e = np.exp(raw - raw.max(axis=1, keepdims=True))
    return e / e.sum(axis=1, keepdims=True)


def nli_label(p_contra, p_entail, p_neutral) -> str:
    best = max(p_contra, p_entail, p_neutral)
    if best == p_entail:
        return "SUPPORT"
    if best == p_contra:
        return "CONTRADICT"
    return "NEI"


def nli_whole(test, nli):
    probs = to_probs(nli([(text_of(p), p["claim"]) for p in test]))
    c, e, n = (NLI_ORDER.index(x) for x in ("contradiction", "entailment", "neutral"))
    return [nli_label(r[c], r[e], r[n]) for r in probs]


def nli_best_sentence(test, nli):
    """Score the claim against every sentence; the strongest entailment or contradiction decides."""
    flat, owner = [], []
    for i, p in enumerate(test):
        for s in p["sentences"]:
            flat.append((s, p["claim"]))
            owner.append(i)
    probs = to_probs(nli(flat))
    c, e = NLI_ORDER.index("contradiction"), NLI_ORDER.index("entailment")
    best_e = [0.0] * len(test)
    best_c = [0.0] * len(test)
    for i, r in zip(owner, probs):
        best_e[i] = max(best_e[i], float(r[e]))
        best_c[i] = max(best_c[i], float(r[c]))
    preds = []
    for be, bc in zip(best_e, best_c):
        if max(be, bc) < 0.5:
            preds.append("NEI")
        else:
            preds.append("SUPPORT" if be >= bc else "CONTRADICT")
    return preds


FALLBACK_NLI = "cross-encoder/nli-roberta-base"  # same output order; needs no sentencepiece


def nli_model(name: str):
    """Load the NLI cross-encoder; if it cannot load (DeBERTa-v3's tokenizer needs the
    sentencepiece package), fall back to a RoBERTa NLI model and say so."""
    from sentence_transformers import CrossEncoder
    try:
        model = CrossEncoder(name, max_length=512)
    except Exception as exc:
        print(f"Could not load {name} ({exc.__class__.__name__}: {exc}).\nFalling back to {FALLBACK_NLI}.")
        name = FALLBACK_NLI
        model = CrossEncoder(name, max_length=512)
    predict = lambda pairs: model.predict(pairs, batch_size=16, show_progress_bar=len(pairs) > 200)
    predict.model_name = name
    return predict


def evaluate(train, dev, encode, nli):
    gold = [p["label"] for p in dev]
    results, preds = [], {}
    sim_pred, threshold = similarity_verifier(train, dev, encode)
    preds["Similarity threshold"] = sim_pred
    preds["NLI, whole abstract"] = nli_whole(dev, nli)
    preds["NLI, best sentence"] = nli_best_sentence(dev, nli)
    for name, pred in preds.items():
        lo, hi = bootstrap_ci(gold, pred)
        results.append({"verifier": name, **scores(gold, pred), "macro_F1_CI95_low": lo, "macro_F1_CI95_high": hi})
    majority = max(LABELS, key=lambda l: gold.count(l))
    results.append({"verifier": f"Majority class ({NAMES[majority]})", **scores(gold, [majority] * len(gold)),
                    "macro_F1_CI95_low": None, "macro_F1_CI95_high": None})
    return results, preds, threshold


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=rb.DEFAULT_MODEL, help="embedding model for the similarity baseline")
    parser.add_argument("--nli", default=NLI_MODEL)
    args = parser.parse_args(argv)

    folder = download_scifact_claims()
    train, dev = load_pairs(folder, "train"), load_pairs(folder, "dev")
    count = lambda ps: {NAMES[l]: sum(p["label"] == l for p in ps) for l in LABELS}
    print(f"SciFact claim-abstract pairs: train {len(train)} {count(train)}, dev {len(dev)} {count(dev)}")

    encode = rb.sentence_transformer_encoder(args.model)
    nli = nli_model(args.nli)
    used_nli = getattr(nli, "model_name", args.nli)
    print(f"NLI model: {used_nli}")
    results, preds, threshold = evaluate(train, dev, encode, nli)

    out = rb.RESULTS_DIR / "scifact" / "e3_verifier"
    rb.write_csv(out / "summary.csv", results)
    rb.write_csv(out / "predictions_dev.csv", [
        {"claim_id": p["claim_id"], "doc_id": p["doc_id"], "claim": p["claim"], "gold": NAMES[p["label"]],
         **{name: NAMES[preds[name][i]] for name in preds}} for i, p in enumerate(dev)])
    with open(out / "config.json", "w", encoding="utf-8") as f:
        json.dump({"split": "dev (test labels are hidden)", "pairs_train": len(train), "pairs_dev": len(dev),
                   "labels_train": count(train), "labels_dev": count(dev), "embedding_model": args.model,
                   "similarity_threshold_from_train": round(threshold, 4), "nli_model": used_nli,
                   "nli_output_order": list(NLI_ORDER), "best_sentence_rule": "max entailment vs max contradiction, NEI if both < 0.5",
                   "confusion_matrices": {"labels": [NAMES[l] for l in LABELS],
                                          **{n: confusion([p["label"] for p in dev], preds[n]) for n in preds}}},
                  f, indent=2)

    print(f"\nSimilarity threshold chosen on train: {threshold:.3f}")
    print(f"\n{'Verifier (dev split)':<34}{'Accuracy':>10}{'Macro-F1':>10}{'  95% CI':>16}"
          f"{'F1 Sup':>9}{'F1 Con':>9}{'F1 Uns':>9}")
    for r in results:
        ci = "" if r["macro_F1_CI95_low"] is None else f"[{r['macro_F1_CI95_low']:.3f}, {r['macro_F1_CI95_high']:.3f}]"
        print(f"{r['verifier']:<34}{r['accuracy']:>10.4f}{r['macro_F1']:>10.4f}{ci:>16}"
              f"{r['F1_Supported']:>9.3f}{r['F1_Contradicted']:>9.3f}{r['F1_Unsupported']:>9.3f}")
    print("\nConfusion matrices (rows = gold, columns = predicted; order Supported, Contradicted, Unsupported):")
    gold = [p["label"] for p in dev]
    for name in preds:
        print(f"  {name}: {confusion(gold, preds[name])}")
    print(f"\nSaved results in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
