"""정제 단계 검증 — 정규화·3-gram 자카드·근사 중복 제거."""
import pandas as pd
import pytest

from clean_records import char_ngrams, dedup_near, jaccard, normalize_text


def test_normalize_text_lowercases_and_collapses_space():
    assert normalize_text("  Korean   WAR Report ") == "korean war report"
    # 구두점은 공백으로 바뀌고 다시 하나의 공백으로 접힌다
    assert normalize_text("Report, 1951.") == "report 1951"
    assert normalize_text(None) == ""
    assert normalize_text(1951) == ""


def test_char_ngrams_shape():
    grams = char_ngrams("korean", n=3)
    assert grams == {"kor", "ore", "rea", "ean"}
    assert char_ngrams("ab", n=3) == {"ab"}
    assert char_ngrams("", n=3) == set()


def test_jaccard_identical_and_disjoint():
    a = char_ngrams("korean war report")
    assert jaccard(a, a) == pytest.approx(1.0)
    assert jaccard(char_ngrams("abc"), char_ngrams("xyz")) == 0.0
    assert jaccard(set(), a) == 0.0


def _df(rows):
    return pd.DataFrame({
        "naId": [r[0] for r in rows],
        "title": [r[1] for r in rows],
        "_title_norm": [normalize_text(r[1]) for r in rows],
    })


def test_dedup_near_keeps_first_of_cluster():
    df = _df([
        ("1", "Korean War operations report"),
        ("2", "Korean War operations report."),   # 마침표만 다름
        ("3", "Photographs of Seoul"),
    ])
    kept, dropped = dedup_near(df.copy(), 0.92)
    assert len(dropped) == 1
    assert dropped[0]["dropped"] == 1
    assert list(kept["naId"]) == ["1", "3"]


def test_dedup_near_catches_duplicate_across_length_buckets():
    """길이가 10자 이상 차이 나는 중복도 잡아야 한다(2026-12-08 블로킹 수정)."""
    base = "Korean War operations report of the first cavalry division"
    df = _df([
        ("1", base),
        ("2", base + " with maps and annexes"),   # 길이 버킷이 다른 중복
        ("3", "Photographs of Seoul in 1953"),
    ])
    assert len(df.loc[1, "_title_norm"]) // 10 != len(df.loc[2, "_title_norm"]) // 10
    kept, dropped = dedup_near(df.copy(), 0.70)   # 이 쌍의 자카드 ≈ 0.723
    assert [d["dropped"] for d in dropped] == [1]
    assert list(kept["naId"]) == ["1", "3"]


def test_dedup_threshold_high_keeps_distinct_titles():
    df = _df([
        ("1", "Korean War report"),
        ("2", "Korean War operations report"),
    ])
    kept, dropped = dedup_near(df.copy(), 0.999)
    assert len(kept) == 2 and not dropped


def test_dedup_empty_and_single_rows():
    empty = _df([])
    kept, dropped = dedup_near(empty, 0.92)
    assert len(kept) == 0 and not dropped

    one = _df([("1", "Only record")])
    kept, dropped = dedup_near(one, 0.92)
    assert len(kept) == 1 and not dropped
