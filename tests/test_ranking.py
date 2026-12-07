"""랭킹 알고리즘 검증.

BM25·TF-IDF 점수는 공식을 그대로 옮겨 적은 기대값으로 검증하지 않는다
(구현과 같은 실수를 공유한다). 대신 알고리즘이 반드시 만족해야 할
**성질**을 확인하고, RRF 처럼 계산이 단순한 것은 정확한 값으로 고정한다.
"""
import numpy as np
import pandas as pd
import pytest

from fuse_rankings import rrf
from run_discovery import rank, vectorize_embedding, vectorize_lexical


# ------------------------------------------------------------------
#  Reciprocal Rank Fusion
# ------------------------------------------------------------------
def _rankings():
    a = pd.DataFrame({
        "query_id": ["q1"] * 3,
        "record_id": ["d1", "d2", "d3"],
        "rank": [1, 2, 3],
        "method": ["lexical"] * 3,
    })
    b = pd.DataFrame({
        "query_id": ["q1"] * 3,
        "record_id": ["d2", "d1", "d3"],
        "rank": [1, 2, 3],
        "method": ["embedding"] * 3,
    })
    return {"lexical": a, "embedding": b}


def test_rrf_exact_scores():
    fused = rrf(_rankings(), k=60)
    score = dict(zip(fused["record_id"], fused["score"]))
    # d1: 1/61 + 1/62, d2: 1/62 + 1/61 (동점), d3: 1/63 +  aesthetically 1/63
    assert score["d1"] == pytest.approx(1 / 61 + 1 / 62)
    assert score["d2"] == pytest.approx(1 / 61 + 1 / 62)
    assert score["d3"] == pytest.approx(2 / 63)


def test_rrf_is_scale_free():
    """점수를 1000배 해도(순위가 같다면) 결과가 같아야 한다 — RRF 의 존재 이유."""
    base = _rankings()
    scaled = {m: df.assign(rank=df["rank"] * 1) for m, df in base.items()}
    scaled["lexical"]["score"] = 1234.5
    a = rrf(base, k=60)
    b = rrf(scaled, k=60)
    pd.testing.assert_series_equal(a["record_id"], b["record_id"])


def test_rrf_orders_by_summed_reciprocal_rank():
    fused = rrf(_rankings(), k=60)
    assert list(fused["record_id"])[:2] in (["d1", "d2"], ["d2", "d1"])
    assert fused["record_id"].iloc[-1] == "d3"
    assert list(fused["rank"]) == [1, 2, 3]


def test_rrf_deterministic_tie_break():
    """동점은 record_id 오름차순으로 고정 — 같은 입력이면 항상 같은 순서."""
    d = _rankings()
    one = rrf(d, k=60)
    two = rrf(d, k=60)
    assert list(one["record_id"]) == list(two["record_id"])
    assert one["record_id"].iloc[0] == "d1"


def test_rrf_with_single_method_is_identity():
    """방법이 하나면 융합은 원래 순위를 그대로 보존한다."""
    rankings = _rankings()
    fused = rrf({"lexical": rankings["lexical"]}, k=60)
    assert list(fused["record_id"]) == ["d1", "d2", "d3"]


# ------------------------------------------------------------------
#  벡터화 · 랭킹
# ------------------------------------------------------------------
DOCS = [
    "Korean War operations report of the 1st cavalry division",
    "Photographs of Seoul in 1953, refugee relief",
    "Treaty correspondence between embassy and legation",
    "Military government ordinance for provincial administration",
]


def test_lexical_ranking_puts_exact_match_first():
    doc_mat, qry_mat, backend = vectorize_lexical(DOCS, ["refugee relief photographs"])
    assert backend == "tfidf"
    out = rank(doc_mat, qry_mat, [f"d{i}" for i in range(len(DOCS))],
               ["q1"], "lexical", backend)
    assert out.iloc[0]["record_id"] == "d1"
    assert list(out["rank"]) == [1, 2, 3, 4]


def test_ranking_scores_are_sorted_descending():
    doc_mat, qry_mat, backend = vectorize_lexical(DOCS, ["treaty embassy"])
    out = rank(doc_mat, qry_mat, [f"d{i}" for i in range(len(DOCS))],
               ["q1"], "lexical", backend)
    scores = out["score"].to_numpy()
    assert np.all(np.diff(scores) <= 1e-12)


def test_embedding_fallback_is_deterministic():
    """sentence-transformers 가 없어도 해싱 경로로 같은 벡터가 나와야 한다."""
    m1, q1, b1 = vectorize_embedding(DOCS, ["korean war"], "no/such-model", "hashing", 7)
    m2, q2, b2 = vectorize_embedding(DOCS, ["korean war"], "no/such-model", "hashing", 7)
    assert b1 == b2 == "hashing-svd128"
    assert np.allclose(m1, m2)
    assert np.allclose(q1, q2)


def test_rank_handles_multiple_queries():
    doc_mat, qry_mat, backend = vectorize_lexical(DOCS, ["refugee", "treaty"])
    out = rank(doc_mat, qry_mat, [f"d{i}" for i in range(len(DOCS))],
               ["q1", "q2"], "lexical", backend)
    assert set(out["query_id"]) == {"q1", "q2"}
    assert len(out) == 8
    for qid, g in out.groupby("query_id"):
        assert list(g["rank"]) == [1, 2, 3, 4]
