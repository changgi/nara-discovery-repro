"""수집 단계 스키마 계약 검증.

API 필드명은 언제든 바뀔 수 있으므로, 계약(normalize 결과의 키)을 테스트로
고정한다. 필드명이 바뀌면 이 테스트가 먼저 깨지고, 고칠 곳은 fetch_nara.normalize()
하나뿐이라는 사실이 드러난다.
"""
import json

from fetch_nara import fetch_offline, normalize

CONTRACT = {"naId", "title", "description", "recordGroup", "year", "level", "_query_id"}


def test_normalize_contract_keys():
    raw = {
        "naId": "12345678",
        "title": "  Korean War operations report  ",
        "scopeAndContentNote": "Report of the 1st cavalry division.",
        "recordGroupNumber": "RG 407",
        "year": 1951,
        "levelOfDescription": "item",
    }
    out = normalize(raw, "korean_war")
    assert CONTRACT <= set(out)
    assert out["naId"] == "12345678"
    assert out["title"] == "Korean War operations report"   # 좌우 공백 제거
    assert out["description"] == "Report of the 1st cavalry division."
    assert out["recordGroup"] == "RG 407"
    assert out["year"] == 1951
    assert out["level"] == "item"
    assert out["_query_id"] == "korean_war"


def test_normalize_missing_fields_become_empty_strings():
    out = normalize({"naId": "1"}, "q")
    assert out["title"] == ""
    assert out["description"] == ""
    assert out["recordGroup"] == ""
    assert out["level"] == ""
    assert out["year"] is None


def test_normalize_accepts_alternative_field_names():
    raw = {"naId": "2", "title": "T", "description": "D",
           "recordGroup": "RG 59", "level": "fileUnit", "year": 1947}
    out = normalize(raw, "q")
    assert out["description"] == "D"
    assert out["recordGroup"] == "RG 59"
    assert out["level"] == "fileUnit"


def test_offline_fetch_filters_year_window(tmp_path):
    fixture = [
        {"naId": "1", "title": "A", "year": 1946, "_topic": "t1"},
        {"naId": "2", "title": "B", "year": 1951, "_topic": "t1"},
        {"naId": "3", "title": "C", "year": 1960, "_topic": "t2"},
    ]
    fpath = tmp_path / "fix.json"
    fpath.write_text(json.dumps(fixture, ensure_ascii=False), encoding="utf-8")
    out_path = tmp_path / "raw.jsonl"
    log_path = tmp_path / "log.txt"

    with open(log_path, "w", encoding="utf-8") as log:
        n = fetch_offline(
            {"id": "korean_war", "q": "Korean War",
             "start_year": 1950, "end_year": 1953},
            str(fpath), str(out_path), log,
        )

    rows = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines()]
    assert n == 1
    assert rows[0]["naId"] == "2"
    assert rows[0]["_query_id"] == "korean_war"
    assert rows[0]["_meta"]["endpoint"].startswith("fixture://")
    assert "fetched_at" in rows[0]["_meta"]
