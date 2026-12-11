# Retrieval Research and ML Results

This report brings together the saved retrieval experiments and the adaptive
retrieval run reported in the terminal. The experiment scripts and CSV/JSON
outputs remain the source of truth; this document summarizes their methods and
results for the project report.

## Research question

Does combining keyword retrieval (BM25) and semantic retrieval (dense
embeddings) improve ranked scientific-paper retrieval, and can a machine
learning model choose which retriever to use for each query?

## Experimental setup

The experiments use the test relevance judgments from the BEIR SciFact and
NFCorpus datasets. SciFact has 5,183 documents and 300 test queries; NFCorpus
has 3,633 documents and 323 test queries. SciFact adaptive retrieval additionally
uses its separate 809-query training split.

The three retrieval methods are:

- **BM25:** lexical term matching using `rank_bm25` BM25Okapi (k1=1.5, b=0.75).
- **Dense:** cosine-equivalent ranking by inner product of L2-normalized
  Sentence-Transformers embeddings. The experiments use
  `sentence-transformers/all-MiniLM-L6-v2`.
- **Hybrid (RRF):** Reciprocal Rank Fusion of the BM25 and dense rankings,
  using 100 candidates from each and RRF k=60.

Retrieval quality is averaged over queries using Recall@10, MRR@10 and nDCG@10.
Paired Wilcoxon signed-rank tests compare per-query nDCG@10 scores. A p-value
below 0.05 is treated as statistically significant for these comparisons.

## E1: BM25, dense and hybrid retrieval

### Results across previous runs

| Dataset / run | Method | Recall@10 | MRR@10 | nDCG@10 |
|---|---|---:|---:|---:|
| SciFact, default model length | BM25 | 0.7906 | 0.6377 | 0.6691 |
| SciFact, default model length | Dense | 0.7900 | 0.6055 | 0.6479 |
| SciFact, default model length | Hybrid (RRF) | **0.8152** | **0.6455** | **0.6833** |
| SciFact, max sequence length 512 | BM25 | 0.7906 | 0.6377 | 0.6691 |
| SciFact, max sequence length 512 | Dense | 0.7897 | 0.6065 | 0.6496 |
| SciFact, max sequence length 512 | Hybrid (RRF) | **0.8212** | **0.6532** | **0.6893** |
| NFCorpus | BM25 | 0.1525 | 0.5229 | 0.3100 |
| NFCorpus | Dense | 0.1590 | 0.5076 | 0.3184 |
| NFCorpus | Hybrid (RRF) | **0.1646** | **0.5421** | **0.3353** |

Hybrid has the highest score on all three metrics in each saved baseline run.
On the SciFact default-length run, hybrid's nDCG@10 is 0.0142 above BM25 and
0.0354 above dense retrieval. On the 512-token SciFact run, the corresponding
gains are 0.0202 and 0.0398. On NFCorpus, the gains are 0.0254 and 0.0170.

### Significance and RRF robustness

| Run | Hybrid vs BM25 (p, nDCG@10) | Hybrid vs Dense (p, nDCG@10) |
|---|---:|---:|
| SciFact, default model length | 0.2159 | **0.0085** |
| SciFact, max sequence length 512 | 0.0821 | **0.0024** |
| NFCorpus | **0.0002** | 0.0597 |

At the 0.05 threshold, hybrid is significantly better than dense on both
SciFact runs and significantly better than BM25 on NFCorpus. The other
comparisons do not meet that threshold. In particular, higher average scores
alone do not establish significant improvement.

The saved RRF sensitivity runs show the following hybrid nDCG@10 scores:

| RRF k | SciFact (512-token run) | NFCorpus |
|---:|---:|---:|
| 10 | 0.7065 | 0.3430 |
| 30 | 0.6935 | 0.3413 |
| 60 | 0.6893 | 0.3353 |
| 100 | 0.6877 | 0.3336 |

These are sensitivity checks, not a basis for changing the fixed reported
setting after viewing the results. The default-length legacy SciFact folder
contains the summary and per-query results but no saved RRF sensitivity file.

## E5: Adaptive retrieval with machine learning

For each query, E5 runs all three retrievers and labels the query with the
method having the highest nDCG@10; ties prefer Hybrid, then BM25, then Dense.
The classifier uses 16 query and retrieval-output features, including query
term/IDF statistics, top-score gaps, score-list shapes and overlap between the
BM25 and dense top-10 lists.

Two classifiers are trained on the SciFact train split (809 queries) and
evaluated on the held-out test split (300 queries):

- **Logistic regression:** standardized input features, class-balanced training.
- **Random forest:** 300 trees, minimum leaf size 3, class-balanced training.

### Test-set comparison

| Strategy | nDCG@10 | p vs Always Hybrid |
|---|---:|---:|
| Always BM25 | 0.6691 | 0.2159 |
| Always Dense | 0.6479 | 0.0085 |
| Always Hybrid | 0.6833 | — |
| Classifier: Logistic regression | **0.7048** | 0.0621 |
| Classifier: Random forest | 0.6985 | 0.1573 |
| Oracle: best method for each test query | 0.7716 | <0.0001 |

Logistic regression has the highest measured nDCG@10 among the deployable
strategies in this run, 0.0215 above always-hybrid. Random forest is 0.0152
above always-hybrid. Neither learned strategy's paired comparison with
always-hybrid is statistically significant at p<0.05 (p=0.0621 and p=0.1573,
respectively). The oracle is an unattainable upper bound: it uses the test
relevance judgments to choose the best method per query.

### Classifier diagnostics and interpretation

| Classifier | 5-fold CV accuracy on train | Test accuracy | Test choices: BM25 / Dense / Hybrid |
|---|---:|---:|---:|
| Logistic regression | 0.5414 | 0.5567 | 80 / 84 / 136 |
| Random forest | 0.6613 | **0.6667** | 49 / 72 / 179 |

Test-set best-method labels are BM25=39, Dense=37 and Hybrid=224. Random forest
predicts those labels more accurately, but logistic regression achieves the
higher retrieval nDCG@10. This is possible because classification accuracy
counts every incorrect method choice equally, while retrieval nDCG reflects how
much ranking quality is lost or gained for each query.

The five highest random-forest feature importances are:

| Feature | Importance |
|---|---:|
| Dense top-1 score relative to mean top-10 score | 0.130 |
| BM25 top-score gap | 0.121 |
| Dense top-score gap | 0.120 |
| BM25 top-1 score relative to mean top-10 score | 0.101 |
| BM25 top-1 score | 0.093 |

This suggests the model relies most on how confident or separated the
retrievers' top scores appear. Feature importance is predictive association,
not evidence that any feature causes better retrieval.

## Conclusion and limitations

The saved experiments support hybrid RRF as a strong baseline across both
datasets, with significance varying by dataset and comparator. In the SciFact
adaptive run, both classifiers improve mean test nDCG@10 over always-hybrid,
but the improvements are not statistically significant at the chosen
threshold. Logistic regression gives the best observed adaptive nDCG@10;
random forest gives the best label-prediction accuracy.

These are benchmark retrieval results, not an evaluation of end-to-end
question answering or citation correctness. The adaptive experiment uses one
dataset split and one embedding model, so results should not be generalized to
other corpora or models without further evaluation. Dense retrieval also has a
substantial embedding cost on first run; corpus embeddings are cached for
subsequent adaptive runs.

## Reproducing the terminal runs

From the project root in Windows PowerShell:

```powershell
experiments\venv\Scripts\Activate.ps1
python -m pytest -q experiments
python experiments\retrieval_baselines.py
python experiments\retrieval_baselines.py --max-seq-length 512
python experiments\retrieval_baselines.py --dataset nfcorpus
python experiments\adaptive_retrieval.py
```

The reported test run completed with **8 passed**. Baseline CSV/JSON files are
under `experiments/results/<dataset>/`; adaptive outputs are under
`experiments/results/<dataset>/e5_adaptive/`. The latest adaptive run reported
the default dense-model input limit of 256 word pieces. Its generated
`summary.csv`, `config.json`, `feature_importance.csv` and per-query output are
the detailed records behind the E5 tables above.
