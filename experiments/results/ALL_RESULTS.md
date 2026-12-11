# All experiment results

## nfcorpus/all-MiniLM-L6-v2

| method | Recall@10 | MRR@10 | nDCG@10 |
|---|---|---|---|
| BM25 | 0.1525 | 0.5229 | 0.3100 |
| Dense | 0.1590 | 0.5076 | 0.3184 |
| Hybrid (RRF) | 0.1646 | 0.5421 | 0.3353 |

## nfcorpus/all-mpnet-base-v2

| method | Recall@10 | MRR@10 | nDCG@10 |
|---|---|---|---|
| BM25 | 0.1525 | 0.5229 | 0.3100 |
| Dense | 0.1666 | 0.5218 | 0.3342 |
| Hybrid (RRF) | 0.1670 | 0.5609 | 0.3419 |

## nfcorpus/bge-small-en-v1.5

| method | Recall@10 | MRR@10 | nDCG@10 |
|---|---|---|---|
| BM25 | 0.1525 | 0.5229 | 0.3100 |
| Dense | 0.1623 | 0.5417 | 0.3415 |
| Hybrid (RRF) | 0.1652 | 0.5596 | 0.3454 |

## nfcorpus/e2_rerank_ms-marco-MiniLM-L-6-v2

| setting | nDCG@10 | Recall@10 | MRR@10 | P@5 | p_nDCG_vs_no_rerank |
|---|---|---|---|---|---|
| No rerank (hybrid) | 0.3353 | 0.1646 | 0.5421 | 0.3115 | — |
| Rerank top 10 | 0.3460 | 0.1646 | 0.5660 | 0.3245 | 0.0199 |
| Rerank top 20 | 0.3526 | 0.1650 | 0.5726 | 0.3257 | 0.0021 |
| Rerank top 50 | 0.3528 | 0.1641 | 0.5735 | 0.3282 | 0.0037 |

## nfcorpus/e5_adaptive

| strategy | nDCG@10 | p_vs_always_hybrid |
|---|---|---|
| Always BM25 | 0.3100 | 0.0002 |
| Always Dense | 0.3184 | 0.0597 |
| Always Hybrid | 0.3353 | — |
| Classifier: Logistic regression | 0.3398 | 0.3107 |
| Classifier: Random forest | 0.3393 | 0.1995 |
| Oracle (best method per query) | 0.3885 | 0.0000 |

## scifact/all-MiniLM-L6-v2_len512

| method | Recall@10 | MRR@10 | nDCG@10 |
|---|---|---|---|
| BM25 | 0.7906 | 0.6377 | 0.6691 |
| Dense | 0.7897 | 0.6065 | 0.6496 |
| Hybrid (RRF) | 0.8212 | 0.6532 | 0.6893 |

## scifact/all-mpnet-base-v2

| method | Recall@10 | MRR@10 | nDCG@10 |
|---|---|---|---|
| BM25 | 0.7906 | 0.6377 | 0.6691 |
| Dense | 0.7901 | 0.6105 | 0.6504 |
| Hybrid (RRF) | 0.8237 | 0.6519 | 0.6902 |

## scifact/allenai-specter

| method | Recall@10 | MRR@10 | nDCG@10 |
|---|---|---|---|
| BM25 | 0.7906 | 0.6377 | 0.6691 |
| Dense | 0.6363 | 0.4344 | 0.4796 |
| Hybrid (RRF) | 0.7833 | 0.5922 | 0.6353 |

## scifact/bge-small-en-v1.5

| method | Recall@10 | MRR@10 | nDCG@10 |
|---|---|---|---|
| BM25 | 0.7906 | 0.6377 | 0.6691 |
| Dense | 0.8412 | 0.6924 | 0.7243 |
| Hybrid (RRF) | 0.8452 | 0.6856 | 0.7199 |

## scifact/e2_rerank_bge-reranker-base

| setting | nDCG@10 | Recall@10 | MRR@10 | P@5 | p_nDCG_vs_no_rerank |
|---|---|---|---|---|---|
| No rerank (hybrid) | 0.6833 | 0.8152 | 0.6455 | 0.1680 | — |
| Rerank top 10 | 0.7039 | 0.8152 | 0.6759 | 0.1707 | 0.0449 |
| Rerank top 20 | 0.7109 | 0.8543 | 0.6736 | 0.1713 | 0.0420 |
| Rerank top 50 | 0.6983 | 0.8429 | 0.6603 | 0.1667 | 0.2619 |

## scifact/e2_rerank_ms-marco-MiniLM-L-6-v2

| setting | nDCG@10 | Recall@10 | MRR@10 | P@5 | p_nDCG_vs_no_rerank |
|---|---|---|---|---|---|
| No rerank (hybrid) | 0.6833 | 0.8152 | 0.6455 | 0.1680 | — |
| Rerank top 10 | 0.6896 | 0.8152 | 0.6574 | 0.1693 | 0.4998 |
| Rerank top 20 | 0.6932 | 0.8211 | 0.6612 | 0.1660 | 0.4854 |
| Rerank top 50 | 0.6918 | 0.8256 | 0.6573 | 0.1660 | 0.5932 |

## scifact/e3_verifier

| verifier | accuracy | F1_Supported | F1_Contradicted | F1_Unsupported | macro_F1 | macro_F1_CI95_low | macro_F1_CI95_high |
|---|---|---|---|---|---|---|---|
| Similarity threshold | 0.5588 | 0.6186 | 0.0000 | 0.6304 | 0.4164 | 0.3810 | 0.4510 |
| NLI, whole abstract | 0.4853 | 0.1818 | 0.4828 | 0.6000 | 0.4215 | 0.3635 | 0.4710 |
| NLI, best sentence | 0.5176 | 0.4948 | 0.5000 | 0.5520 | 0.5156 | 0.4578 | 0.5670 |
| Majority class (Supported) | 0.4059 | 0.5774 | 0.0000 | 0.0000 | 0.1925 | — | — |

## scifact/e5_adaptive

| strategy | nDCG@10 | p_vs_always_hybrid |
|---|---|---|
| Always BM25 | 0.6691 | 0.2159 |
| Always Dense | 0.6479 | 0.0085 |
| Always Hybrid | 0.6833 | — |
| Classifier: Logistic regression | 0.7048 | 0.0621 |
| Classifier: Random forest | 0.6985 | 0.1573 |
| Oracle (best method per query) | 0.7716 | 0.0000 |

## scifact

| method | Recall@10 | MRR@10 | nDCG@10 |
|---|---|---|---|
| BM25 | 0.7906 | 0.6377 | 0.6691 |
| Dense | 0.7900 | 0.6055 | 0.6479 |
| Hybrid (RRF) | 0.8152 | 0.6455 | 0.6833 |
