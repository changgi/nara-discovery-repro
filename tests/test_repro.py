"""재현성 검증기 자체 검증 + 산출물 계약.

검증기가 검증 대상과 같은 실수를 하면 아무것도 잡지 못한다. 그래서
(1) compare() 가 실제로 다른 값을 잡는지, (2) 불변식이 깨진 입력을 잡는지를
역방향으로 확인한다.
"""
import json
from pathlib import Path

import pytest

from verify_repro import close, compare, invariants


def _stats(**overrides):
    base = {
        "corpus_n_collected": 10,
        "corpus_n_analyzed": 8,
        "corpus_n_exact_dup": 2,
        "corpus_n_near_dup": 0,
        "corpus_n_short_title": 0,
        "gold_n_annotated": 8,
        "gold_n_resolved": 6,
        "pool_n": 9,
        "lexical_ndcg_at_k": 0.25,
        "lexical_ndcg_at_k_lo": 0.10,
        "lexical_ndcg_at_k_hi": 0.40,
        "lexical_ndcg_at_k_ci": "[0.100, 0.400]",
        "lexical_recall_at_10": 0.5,
    }
    base.update(overrides)
    return base


def test_close_handles_float_and_exact_types():
    assert close(0.1 + 0.2, 0.3, 1e-9)
    assert not close(1.0, 1.0001, 1e-9)
    assert close(True, True, 0)
    assert not close(True, 1, 0)          # bool 과 int 를 섞지 않는다
    assert close("a", "a", 0)


def test_compare_passes_on_identical_stats():
    stats = _stats()
    result = compare(stats, stats)
    assert result["ok"], result
    assert result["diffs"] == []
    assert all(c["ok"] for c in result["invariants"])


def test_compare_detects_value_drift():
    golden = _stats()
    stats = _stats(lexical_ndcg_at_k=0.26)
    result = compare(stats, golden)
    assert not result["ok"]
    assert result["diffs"][0]["key"] == "lexical_ndcg_at_k"


def test_compare_detects_missing_key():
    golden = _stats()
    stats = _stats()
    stats.pop("gold_n_resolved")
    result = compare(stats, golden)
    assert not result["ok"]
    assert "gold_n_resolved" in result["missing"]


def test_compare_ignores_provenance_block():
    golden = _stats()
    stats = _stats()
    stats["_provenance"] = {"generated_at": "2026-12-08T00:00:00Z"}
    assert compare(stats, golden)["ok"]


def test_invariants_catch_incoherent_ci():
    """구간이 점추정을 벗어나면(구 방식의 결함) 불변식이 FAIL 이어야 한다."""
    stats = _stats(lexical_ndcg_at_k_lo=0.4722, lexical_ndcg_at_k=0.3778,
                   lexical_ndcg_at_k_hi=0.80,
                   lexical_ndcg_at_k_ci="[0.472, 0.800]")
    checks = {c["name"]: c for c in invariants(stats)}
    assert not checks["ci_contains_point"]["ok"]


def test_invariants_catch_corpus_imbalance():
    stats = _stats(corpus_n_analyzed=7)   # 10 = 7 + 2 가 아니다
    checks = {c["name"]: c for c in invariants(stats)}
    assert not checks["corpus_balance"]["ok"]


def test_invariants_catch_recall_out_of_range():
    checks = {c["name"]: c for c in invariants(_stats(lexical_recall_at_10=1.4))}
    assert not checks["recall_in_range"]["ok"]


# ------------------------------------------------------------------
#  산출물 계약 (파이프라인 실행 후에만 검사)
# ------------------------------------------------------------------
@pytest.fixture(scope="module")
def root():
    return Path(__file__).resolve().parents[1]


def _skip_if_missing(path: Path):
    if not path.exists():
        pytest.skip(f"{path.name} 없음 — 파이프라인을 먼저 실행하세요")


def test_golden_and_stats_agree(root):
    stats_path = root / "results/final/stats.json"
    golden_path = root / "golden/stats.golden.json"
    _skip_if_missing(stats_path)
    _skip_if_missing(golden_path)
    result = compare(
        json.loads(stats_path.read_text(encoding="utf-8")),
        json.loads(golden_path.read_text(encoding="utf-8")),
    )
    assert result["ok"], result["diffs"][:3]


def test_data_json_contract(root):
    data_path = root / "docs/data.json"
    _skip_if_missing(data_path)
    data = json.loads(data_path.read_text(encoding="utf-8"))
    for key in ("meta", "corpus", "gold", "evaluation", "irr",
                "sensitivity", "provenance"):
        assert key in data, key
    assert data["evaluation"]["methods"], "방법 시리즈가 비어 있다"
    for series in data["evaluation"]["methods"]:
        assert series["method"] and series["per_k"], series


def test_manifest_contract(root):
    path = root / "results/final/repro_manifest.json"
    _skip_if_missing(path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert manifest["schema"].startswith("nara-repro/manifest")
    assert manifest["config_sha256_12"]
    assert manifest["environment"]["python"]
    assert "results/final/stats.json" in manifest["outputs"]
