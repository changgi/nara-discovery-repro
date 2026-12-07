"""평가 단계 검증 — 지표 정의, 정답 구성, 재표집 구간의 정합성."""
import numpy as np
import pandas as pd
import pytest

from evaluate import (
    bootstrap,
    build_gold,
    evaluate_once,
    metrics_at_k,
    paired_delta,
    per_query_metrics,
)


def _ranking():
    return pd.DataFrame({
        "query_id": ["q1"] * 5 + ["q2"] * 5,
        "record_id": [f"d{i}" for i in range(5)] + [f"e{i}" for i in range(5)],
        "rank": [1, 2, 3, 4, 5] * 2,
        "score": [0.9, 0.8, 0.7, 0.6, 0.5] * 2,
        "method": ["lexical"] * 10,
        "backend": ["tfidf"] * 10,
    })


def _gold():
    return pd.DataFrame({
        "query_id": ["q1"] * 5 + ["q2"] * 5,
        "record_id": [f"d{i}" for i in range(5)] + [f"e{i}" for i in range(5)],
        "gold": [1, 0, 1, 0, 0] + [0, 1, 0, 0, 1],
    })


# ------------------------------------------------------------------
#  지표 정의
# ------------------------------------------------------------------
def test_metrics_at_k_hand_counted():
    rels = [1, 0, 1, 0, 0]
    p, r, nd = metrics_at_k(rels, 3, n_relevant_total=2)
    assert p == pytest.approx(2 / 3)
    assert r == pytest.approx(1.0)
    dcg_top = 1.0 + 0.0 + 1 / np.log2(4)
    idcg = 1.0 + 1 / np.log2(3)
    assert nd == pytest.approx(dcg_top / idcg)


def test_metrics_at_k_ignores_items_beyond_k():
    rels = [0, 0, 0, 1]
    p, r, _ = metrics_at_k(rels, 3, n_relevant_total=1)
    assert p == 0.0 and r == 0.0


def test_metrics_at_k_zero_relevant_total():
    p, r, nd = metrics_at_k([0, 0], 2, n_relevant_total=0)
    assert p == 0.0 and r == 0.0 and nd == 0.0


# ------------------------------------------------------------------
#  정답 구성
# ------------------------------------------------------------------
def test_build_gold_keeps_agreements_and_reports_disagreements():
    annot = pd.DataFrame({
        "record_id": ["1", "2", "3"],
        "query_id": ["q1"] * 3,
        "coder_a": [1, 0, 1],
        "coder_b": [1, 1, 0],
    })
    gold, n_unresolved = build_gold(annot)
    assert n_unresolved == 2
    assert list(gold["record_id"]) == ["1"]
    assert int(gold["gold"].iloc[0]) == 1


def test_build_gold_uses_adjudicated_column_when_present():
    annot = pd.DataFrame({
        "record_id": ["1", "2"],
        "query_id": ["q1", "q1"],
        "coder_a": [1, 0],
        "coder_b": [0, 0],
        "adjudicated": [1, 0],
    })
    gold, n_unresolved = build_gold(annot)
    assert n_unresolved == 0
    assert list(gold["gold"]) == [1, 0]


# ------------------------------------------------------------------
#  집계
# ------------------------------------------------------------------
def test_per_query_metrics_are_computed_within_query():
    per_q = per_query_metrics(_ranking(), _gold(), [1, 3])
    assert set(per_q) == {"q1", "q2"}
    assert per_q["q1"][1]["precision"] == pytest.approx(1.0)   # d0 관련
    assert per_q["q2"][1]["precision"] == pytest.approx(0.0)   # e0 비관련
    assert per_q["q2"][3]["recall"] == pytest.approx(0.5)      # 상위 3에 e1 만 (관련 2건)


def test_evaluate_once_equals_macro_average_of_queries():
    per_q = per_query_metrics(_ranking(), _gold(), [3])
    result = evaluate_once(_ranking(), _gold(), [3])
    expected = np.mean([per_q[q][3]["ndcg"] for q in per_q])
    assert result[3]["ndcg"] == pytest.approx(expected)


# ------------------------------------------------------------------
#  재표집 구간
# ------------------------------------------------------------------
def test_bootstrap_interval_contains_point_estimate():
    """2026-12-08 수정 이전에는 판정 문서 재표집 때문에 구간이 점추정을 벗어났다."""
    ranking, gold = _ranking(), _gold()
    point = evaluate_once(ranking, gold, [3])
    ci = bootstrap(ranking, gold, [3], n_boot=400, ci_level=0.95,
                   rng=np.random.default_rng(0), unit="query")
    for metric in ("precision", "recall", "ndcg"):
        lo, hi = ci[3][metric]["lo"], ci[3][metric]["hi"]
        assert lo - 1e-12 <= point[3][metric] <= hi + 1e-12, metric


def test_bootstrap_is_deterministic_for_same_seed():
    ranking, gold = _ranking(), _gold()
    a = bootstrap(ranking, gold, [3], 200, 0.95, np.random.default_rng(5))
    b = bootstrap(ranking, gold, [3], 200, 0.95, np.random.default_rng(5))
    assert a == b


def test_paired_delta_zero_for_identical_rankings():
    ranking = _ranking()
    delta = paired_delta(ranking, ranking, _gold(), 3, 50, 0.95,
                         np.random.default_rng(1))
    assert delta["point"] == pytest.approx(0.0)
    assert delta["lo"] == pytest.approx(0.0)
    assert delta["hi"] == pytest.approx(0.0)
