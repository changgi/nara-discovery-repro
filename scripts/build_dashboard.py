#!/usr/bin/env python3
"""대시보드용 data.json 생성.

원칙은 파이프라인과 같다 — 화면의 숫자를 손으로 쓰지 않는다.
docs/index.html 은 이 파일 하나만 읽어서 모든 수치·그래프를 그린다.

사용
  python scripts/build_dashboard.py                     # 기본 경로
  python scripts/build_dashboard.py --out docs/data.json
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def fnum(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def build(stats: dict, metrics: list[dict], irr: list[dict],
          sensitivity: list[dict], pool: dict) -> dict:
    prov = stats.get("_provenance", {})
    top_k = []
    methods = []
    eval_raw = read_json(ROOT / "results/interim/eval_raw.json", {}) or {}
    for row in metrics:
        k = int(row["k"])
        if k not in top_k:
            top_k.append(k)
        if row["method"] not in methods:
            methods.append(row["method"])
    top_k.sort()

    series = []
    for method in methods:
        rows = [r for r in metrics if r["method"] == method]
        per_k = {}
        for r in rows:
            per_k.setdefault(str(r["k"]), {})[r["metric"]] = {
                "value": fnum(r["value"], 0.0),
                "lo": fnum(r["ci_lo"]),
                "hi": fnum(r["ci_hi"]),
            }
        series.append({
            "method": method,
            "backend": eval_raw.get("methods", {}).get(method, {}).get("backend", ""),
            "per_k": per_k,
        })

    irr_rows = [r for r in irr if r["scope"] == "overall"]
    irr_query = [r for r in irr if r["scope"] == "query"]

    sens = []
    for r in sensitivity:
        sens.append({
            "parameter": r.get("parameter"),
            "value": r.get("value"),
            "method": r.get("method"),
            "n_gold": fnum(r.get("n_gold")),
            "n_relevant": fnum(r.get("n_relevant")),
            "n_analyzed": fnum(r.get("n_analyzed")),
            "n_dropped": fnum(r.get("n_dropped")),
            "ndcg": next((fnum(v) for key, v in r.items()
                          if key.startswith("ndcg_at_")), None),
        })

    data = {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "pipeline_generated_at": prov.get("generated_at"),
            "git_commit": prov.get("git_commit"),
            "config_sha256_12": prov.get("config_sha256_12"),
            "seed": prov.get("seed"),
            "offline_mode": (stats.get("_provenance", {}).get("offline_mode")
                             if isinstance(stats.get("_provenance"), dict) else None),
            "packages": prov.get("packages", {}),
            "title": "NARA 발굴 재현 파이프라인",
        },
        "corpus": {
            "collected": stats.get("corpus_n_collected"),
            "analyzed": stats.get("corpus_n_analyzed"),
            "exact_dup": stats.get("corpus_n_exact_dup"),
            "near_dup": stats.get("corpus_n_near_dup"),
            "short_title": stats.get("corpus_n_short_title"),
            "retention_pct": stats.get("corpus_retention_pct"),
            "dedup_threshold": stats.get("corpus_dedup_threshold"),
        },
        "gold": {
            "annotated": stats.get("gold_n_annotated"),
            "resolved": stats.get("gold_n_resolved"),
            "unresolved": stats.get("gold_n_unresolved"),
            "relevant": stats.get("gold_n_relevant"),
            "queries": stats.get("gold_n_queries"),
            "prevalence": stats.get("gold_prevalence"),
            "pool": pool or {},
        },
        "evaluation": {
            "primary_k": stats.get("eval_primary_k"),
            "bootstrap_n": stats.get("eval_bootstrap_n"),
            "ci_level": stats.get("eval_ci_level"),
            "ci_unit": stats.get("eval_ci_unit"),
            "ci_coarse": stats.get("eval_ci_coarse"),
            "top_k": top_k,
            "methods": series,
            "per_query_ndcg": eval_raw.get("per_query_ndcg_at_k", {}),
            "delta": {
                "mean": stats.get("delta_ndcg_mean"),
                "lo": (eval_raw.get("paired_delta_ndcg") or {}).get("lo"),
                "hi": (eval_raw.get("paired_delta_ndcg") or {}).get("hi"),
                "point": (eval_raw.get("paired_delta_ndcg") or {}).get("point"),
                "excludes_zero": stats.get("delta_ndcg_excludes_zero"),
                "p_gt_zero": stats.get("delta_ndcg_p_gt_zero"),
                "label": "embedding − lexical (nDCG)",
            },
        },
        "irr": {
            "overall": {r["metric"]: {
                "value": fnum(r["value"]),
                "lo": fnum(r.get("ci_lo")),
                "hi": fnum(r.get("ci_hi")),
            } for r in irr_rows},
            "per_query": [{
                "query": r.get("query_id"),
                "metric": r.get("metric"),
                "value": fnum(r.get("value")),
                "n": fnum(r.get("n")),
            } for r in irr_query],
            "n_units": stats.get("irr_n_units"),
            "n_disagreements": stats.get("irr_n_disagreements"),
        },
        "sensitivity": {
            "dedup_thresholds": stats.get("sens_dedup_thresholds"),
            "n_range": stats.get("sens_dedup_n_range"),
            "spread_pct": stats.get("sens_dedup_spread_pct"),
            "gold_rules": stats.get("sens_gold_rules"),
            "stable": stats.get("sens_conclusion_stable"),
            "rows": sens,
        },
        "provenance": {
            "keys": len([k for k in stats if not k.startswith("_")]),
            "manifest": "results/final/stats_manifest.md",
        },
    }
    return data


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stats", default="results/final/stats.json")
    ap.add_argument("--metrics", default="results/tables/tab01_metrics.csv")
    ap.add_argument("--irr", default="results/tables/tab02_irr.csv")
    ap.add_argument("--sensitivity", default="results/tables/tab03_sensitivity.csv")
    ap.add_argument("--pool", default="results/interim/pool_report.json")
    ap.add_argument("--out", default="docs/data.json")
    args = ap.parse_args(argv)

    stats = read_json(ROOT / args.stats)
    if stats is None:
        raise SystemExit(f"{args.stats} 가 없습니다. 파이프라인을 먼저 실행하세요.")
    data = build(
        stats,
        read_csv(ROOT / args.metrics),
        read_csv(ROOT / args.irr),
        read_csv(ROOT / args.sensitivity),
        read_json(ROOT / args.pool, {}) or {},
    )
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[dashboard] {out.relative_to(ROOT)} ({out.stat().st_size:,} bytes, "
          f"{len(data['evaluation']['methods'])} methods)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
