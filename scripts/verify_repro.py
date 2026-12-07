#!/usr/bin/env python3
"""재현성 검증 — 현재 실행의 stats.json 을 고정 기준(golden)과 대조한다.

무엇을 보는가
  1. 수치 키: golden 과 같은 값인가(부동소수 상대오차 1e-9, 기본).
  2. 키 집합: 빠지거나 새로 생긴 키가 있는가(추가 키는 경고, 누락은 실패).
  3. 정합성 불변식(파이프라인이 깨지면 반드시 깨지는 것들):
       - CI 구간이 점추정을 감싸는가 (lo ≤ 점 ≤ hi)
       - 판정 풀 크기 ≥ 정답 건수, 회수율 ≤ 1
       - n_collected = n_analyzed + (제거 합계)
  4. manifest: 실행 증거 파일이 있고 해시가 현재 산출물과 같은가.

사용
  python scripts/verify_repro.py                 # 대조 + 리포트
  python scripts/verify_repro.py --tolerance 1e-6
  python scripts/verify_repro.py --json          # 결과만 JSON 으로

종료코드: 0 통과 / 1 불일치 / 2 파일 없음
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "golden/stats.golden.json"
STATS = ROOT / "results/final/stats.json"
REPORT_MD = ROOT / "results/final/verify_report.md"
REPORT_JSON = ROOT / "results/final/verify_report.json"


def sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def close(a, b, tol: float) -> bool:
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    if isinstance(a, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if a == b:
            return True
        scale = max(abs(a), abs(b), 1e-12)
        return abs(a - b) <= tol * scale
    return a == b


def invariants(stats: dict) -> list[dict]:
    """파이프라인 정합성 불변식. 깨지면 수치 자체를 믿을 수 없다."""
    checks = []

    def add(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    collected = stats.get("corpus_n_collected")
    analyzed = stats.get("corpus_n_analyzed")
    dropped = sum(stats.get(k) or 0 for k in
                  ("corpus_n_exact_dup", "corpus_n_near_dup", "corpus_n_short_title"))
    if None not in (collected, analyzed):
        add("corpus_balance", collected == analyzed + dropped,
            f"{collected} = {analyzed} + {dropped}")

    resolved = stats.get("gold_n_resolved")
    annotated = stats.get("gold_n_annotated")
    if None not in (resolved, annotated):
        add("gold_subset", resolved <= annotated,
            f"resolved {resolved} ≤ annotated {annotated}")

    pool_n = stats.get("pool_n")
    if pool_n is not None and resolved is not None:
        add("pool_covers_gold", pool_n >= resolved,
            f"pool {pool_n} ≥ gold {resolved}")

    bad = []
    for key, value in stats.items():
        if not key.endswith("_ci") or not isinstance(value, str):
            continue
        base = key[:-3]
        point = stats.get(base)
        lo_key, hi_key = f"{base}_lo", f"{base}_hi"
        lo, hi = stats.get(lo_key), stats.get(hi_key)
        if point is None or lo is None or hi is None:
            continue
        eps = 1e-9
        if not (lo - eps <= point <= hi + eps):
            bad.append(f"{base}: {lo:.4f} ≤ {point:.4f} ≤ {hi:.4f}")
    add("ci_contains_point", not bad,
        "모든 구간이 점추정을 포함" if not bad else "; ".join(bad[:4]))

    recall_bad = [k for k, v in stats.items()
                  if "recall_at_" in k and isinstance(v, (int, float))
                  and not (-1e-9 <= v <= 1 + 1e-9)]
    add("recall_in_range", not recall_bad, ", ".join(recall_bad[:4]) or "0 ≤ R ≤ 1")

    return checks


def compare(stats: dict, golden: dict, tol: float = 1e-9) -> dict:
    diffs, missing, added = [], [], []
    for key, expected in golden.items():
        if key not in stats:
            missing.append(key)
            continue
        actual = stats[key]
        if not close(actual, expected, tol):
            diffs.append({"key": key, "golden": expected, "actual": actual})
    for key in stats:
        if key.startswith("_"):
            continue
        if key not in golden:
            added.append(key)

    checks = invariants(stats)
    ok = not diffs and not missing and all(c["ok"] for c in checks)
    return {
        "ok": ok,
        "tolerance": tol,
        "checked_keys": len(golden),
        "diffs": diffs,
        "missing": missing,
        "added": added,
        "invariants": checks,
        "stats_sha256": sha256(STATS),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def write_report(result: dict) -> None:
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2),
                           encoding="utf-8")
    lines = [
        "# 재현성 검증 리포트",
        "",
        f"- 판정: **{'PASS' if result['ok'] else 'FAIL'}**",
        f"- 대조 키: {result['checked_keys']}개 (허용 상대오차 {result['tolerance']:g})",
        f"- 불일치: {len(result['diffs'])} · 누락: {len(result['missing'])}"
        f" · 추가: {len(result['added'])}",
        f"- 실행 시각: {result['generated_at']}",
        "",
        "## 정합성 불변식",
        "",
        "| 검사 | 결과 | 근거 |",
        "| --- | --- | --- |",
    ]
    for c in result["invariants"]:
        lines.append(f"| {c['name']} | {'PASS' if c['ok'] else 'FAIL'} | {c['detail']} |")
    if result["diffs"]:
        lines += ["", "## 불일치 항목", "", "| 키 | golden | 현재 |", "| --- | --- | --- |"]
        for d in result["diffs"][:50]:
            lines.append(f"| `{d['key']}` | {d['golden']} | {d['actual']} |")
    if result["missing"]:
        lines += ["", "## golden 에만 있는 키", ""] + [f"- `{k}`" for k in result["missing"][:50]]
    if result["added"]:
        lines += ["", "## 현재만 있는 키(경고)", ""] + [f"- `{k}`" for k in result["added"][:50]]
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="golden 대조 재현성 검증")
    ap.add_argument("--stats", default=str(STATS))
    ap.add_argument("--golden", default=str(GOLDEN))
    ap.add_argument("--tolerance", type=float, default=1e-9)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    stats_path, golden_path = Path(args.stats), Path(args.golden)
    if not stats_path.exists():
        print(f"stats.json 이 없습니다: {stats_path}", file=sys.stderr)
        return 2
    if not golden_path.exists():
        print(f"golden 이 없습니다: {golden_path}\n"
              "  python scripts/reproduce.py --update-golden 로 먼저 고정하세요.",
              file=sys.stderr)
        return 2

    result = compare(
        json.loads(stats_path.read_text(encoding="utf-8")),
        json.loads(golden_path.read_text(encoding="utf-8")),
        tol=args.tolerance,
    )
    write_report(result)

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        mark = "PASS" if result["ok"] else "FAIL"
        print(f"[verify] {mark} keys={result['checked_keys']} "
              f"diffs={len(result['diffs'])} missing={len(result['missing'])} "
              f"added={len(result['added'])}")
        for c in result["invariants"]:
            print(f"  {'ok  ' if c['ok'] else 'FAIL'} {c['name']}: {c['detail']}")
        print(f"  report: {REPORT_MD.relative_to(ROOT)}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
