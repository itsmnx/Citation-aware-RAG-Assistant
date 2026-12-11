import math

import pytest

from app.models import Paper
from app.retrieval import BM25Index, CrossEncoderReranker, DenseEncoder, chunk_text, reciprocal_rank_fusion
from app.retrieval.fusion import ranks_from_scores
from app.services import EvidenceRankingService


def test_bm25_hand_calculation():
    docs = ["bm25 ranking", "dense vectors", "dense dense"]
    index = BM25Index(docs, k1=1.5, b=0.75)
    scores = index.scores("bm25")
    idf = math.log(1 + (3 - 1 + 0.5) / (1 + 0.5))
    assert math.isclose(scores[0], idf * 1 * 2.5 / (1 + 1.5))  # every doc has length 2 = avgdl
    assert scores[1] == scores[2] == 0.0
    assert ranks_from_scores(index.scores("dense")) == [3, 2, 1]


def test_rrf_matches_methodology_example():
    # A, B, C, D ranked by BM25 as 1, 2, 3, 4 and by semantic as 3, 1, 4, 2
    fused = reciprocal_rank_fusion([[1, 2, 3, 4], [3, 1, 4, 2]], k=60)
    assert ranks_from_scores(fused) == [2, 1, 4, 3]  # B first, then A, D, C
    assert math.isclose(fused[1], 1 / 62 + 1 / 61)


def fake_encoder():
    vocab = ["hybrid", "retrieval", "citation", "claims", "cooking"]

    def encode(texts):
        out = []
        for t in texts:
            v = [t.lower().count(w) + 1e-6 for w in vocab]
            n = math.sqrt(sum(x * x for x in v))
            out.append([x / n for x in v])
        return out

    return DenseEncoder("fake", encode_fn=encode)


PAPERS = [
    Paper(title="Cooking at home", source="t", source_id="1", abstract="cooking recipes"),
    Paper(title="Hybrid retrieval", source="t", source_id="2", abstract="hybrid retrieval combines methods"),
    Paper(title="No abstract", source="t", source_id="3"),
    Paper(title="Checking citation claims", source="t", source_id="4", abstract="citation claims verification"),
]


def test_ranking_with_all_methods():
    result = EvidenceRankingService(fake_encoder()).rank("hybrid retrieval", PAPERS)
    assert result["methods"] == ["bm25", "semantic", "hybrid_rrf"]
    assert result["skipped_without_abstract"] == 1
    top = result["ranked"][0]
    assert PAPERS[top["paper_index"]].source_id == "2"
    assert top["bm25_rank"] == 1 and top["semantic_rank"] == 1 and top["rrf_score"] is not None
    assert sorted(r["final_rank"] for r in result["ranked"]) == [1, 2, 3]


def test_ranking_falls_back_to_bm25_without_semantic():
    encoder = DenseEncoder("none")
    encoder.package_installed = staticmethod(lambda: False)
    result = EvidenceRankingService(encoder).rank("hybrid retrieval", PAPERS)
    assert result["methods"] == ["bm25"]
    assert result["semantic"]["used"] is False and "not installed" in result["semantic"]["reason"]
    assert result["ranked"][0]["semantic_rank"] is None
    assert PAPERS[result["ranked"][0]["paper_index"]].source_id == "2"


def test_ranking_with_no_abstracts():
    result = EvidenceRankingService(fake_encoder()).rank("q", [PAPERS[2]])
    assert result["ranked"] == [] and result["skipped_without_abstract"] == 1


def test_chunking_preserves_source_offsets_and_overlap():
    chunks = chunk_text("alpha beta gamma delta epsilon", chunk_size=3, overlap=1)
    assert [chunk.text for chunk in chunks] == ["alpha beta gamma", "gamma delta epsilon"]
    assert chunks[0].start_offset == 0
    assert chunks[0].end_offset == len("alpha beta gamma")
    assert chunks[1].text == "alpha beta gamma delta epsilon"[chunks[1].start_offset:chunks[1].end_offset]
    assert chunk_text(" \n\t ") == []
    with pytest.raises(ValueError):
        chunk_text("words", chunk_size=3, overlap=3)


def test_reranker_can_reorder_bm25_and_semantic_candidates():
    reranker = CrossEncoderReranker(
        "fake",
        score_fn=lambda query, documents: [0.1 if "first" in text else 0.9 for text in documents],
    )
    papers = [
        Paper(title="First result", source="t", source_id="1", abstract="retrieval evidence first"),
        Paper(title="Second result", source="t", source_id="2", abstract="retrieval evidence second"),
    ]
    result = EvidenceRankingService(fake_encoder(), reranker=reranker).rank("retrieval", papers)
    assert result["reranker"]["used"] is True
    assert result["methods"][-1] == "cross_encoder"
    assert result["ranked"][0]["paper_index"] == 1
    assert result["ranked"][0]["reranker_score"] == 0.9


def test_reranker_failure_falls_back_to_fusion():
    reranker = CrossEncoderReranker("fake", score_fn=lambda query, documents: [float("nan")] * len(documents))
    result = EvidenceRankingService(fake_encoder(), reranker=reranker).rank("hybrid", PAPERS)
    assert result["reranker"]["used"] is False
    assert "non-finite" in result["reranker"]["reason"]
    assert result["ranked"][0]["paper_index"] == 1


def test_fusion_rejects_mismatched_rankings_and_invalid_scores():
    with pytest.raises(ValueError, match="same number"):
        reciprocal_rank_fusion([[1, 2], [1]], k=60)
    with pytest.raises(ValueError, match="positive integer"):
        reciprocal_rank_fusion([[0]], k=60)
    with pytest.raises(ValueError, match="finite"):
        ranks_from_scores([float("nan")])
