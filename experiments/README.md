# Experiments

Kept separate from the app so each method is evaluated under the same conditions.

## E1: BM25 vs semantic vs hybrid retrieval

```powershell
cd project-code
python -m venv experiments\venv
experiments\venv\Scripts\Activate.ps1
pip install -r experiments\requirements.txt
python -m pytest -q experiments            # 4 checks, no download needed
python experiments\retrieval_baselines.py  # SciFact; downloads data and model once
```

First run downloads SciFact (about 3 MB) and the MiniLM model (about 90 MB), then
embeds about 5,000 abstracts on the CPU. Expect roughly 5-15 minutes.

Each run saves to its own folder, `experiments/results/<dataset>/<model>[_len512][_kN]/`:
`summary.csv`, `per_query.csv`, `rrf_sensitivity.csv`, `config.json`.
(The first SciFact run, made before this layout, is in `experiments/results/scifact/`.)

| Check | Command |
|---|---|
| Second dataset | `python experiments\retrieval_baselines.py --dataset nfcorpus` |
| Truncation check | `python experiments\retrieval_baselines.py --max-seq-length 512` |
| Another model | `python experiments\retrieval_baselines.py --model BAAI/bge-small-en-v1.5` |
| Per-query analysis | `python experiments\analyze_per_query.py experiments\results\scifact` |

The RRF sensitivity check (k = 10, 30, 60, 100) runs inside every run and is printed at the end.

Settings are fixed in the script (model, 100 candidates, RRF k = 60, cut-off 10).
Do not change them after seeing results; report what the run gives.

## E5: adaptive retrieval (the trained component)

A small classifier (logistic regression and random forest, scikit-learn) learns from
features of each query which retriever (BM25, dense or hybrid) gives the best nDCG@10.
It trains on the dataset's **train** split and is tested on the **test** split, so no test
query is used for training. It is compared with always-BM25, always-dense, always-hybrid
and an oracle that picks the best method for every query (the upper bound).

```powershell
python experiments\adaptive_retrieval.py                     # SciFact
python experiments\adaptive_retrieval.py --dataset nfcorpus
```

Results: `experiments/results/<dataset>/e5_adaptive/` (summary, per-query choices,
feature importance, features, config with accuracies and confusion matrices).
Corpus embeddings are cached in `experiments/data/<dataset>/`, so later runs skip the
slow encoding step.

## Run everything at once

```powershell
powershell -ExecutionPolicy Bypass -File experiments\run_all.ps1
```

Runs, in order: tests, E5 on NFCorpus, E3 verifier, E2 reranker (SciFact, NFCorpus),
E1b embedding models (BGE-small, MPNet on both datasets; SPECTER on SciFact), the BGE
reranker on SciFact, and finally `collect_results.py`, which writes every result table
into `experiments/results/ALL_RESULTS.md`. Logs go to `experiments/results/logs/`.
Roughly 3 to 4 hours on a laptop CPU; a failed step does not stop the others.

| Script | Experiment |
|---|---|
| `rerank_experiment.py` | E2: cross-encoder reranking of the hybrid top 10/20/50 |
| `verify_claims.py` | E3: similarity threshold vs NLI (whole abstract, best sentence) on SciFact dev claims |
| `collect_results.py` | Gathers all `summary.csv` files into one Markdown file |
