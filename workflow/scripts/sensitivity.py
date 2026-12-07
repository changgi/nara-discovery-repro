"""
8단계: 민감도 분석.

이 파이프라인에는 정당화가 필요한 임의 선택이 둘 있다.

  (1) 근사 중복 임계값 0.92 — 왜 0.92 인가?
  (2) 정답 구성 규칙 "두 코더 합치 건만 채택" — 다른 규칙이면 결론이 바뀌는가?

심사에서 반드시 묻는 지점이므로, 값을 바꿔가며 결론이 흔들리는지 미리 확인해
표로 제시한다. 결론이 흔들린다면 그 사실 자체가 보고해야 할 결과다.
숨기고 하나만 제시하는 것보다, 흔들리는 범위를 보여주는 편이 방어에 유리하다.

산출
  tab03_sensitivity.csv  — 임계값·규칙별 결과
  sensitivity_raw.json   — stats.json 에 실릴 요약
"""

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from clean_records import char_ngrams, dedup_near, normalize_text  # noqa: E402
from evaluate import evaluate_once  # noqa: E402


# ------------------------------------------------------------------
#  (1) 중복 제거 임계값
# ------------------------------------------------------------------
def sweep_dedup(raw_paths, thresholds, min_title_len):
    rows = []
    records = []
    for path in raw_paths:
        with open(path, encoding="utf-8") as fh:
            records += [json.loads(l) for l in fh if l.strip()]

    base = pd.DataFrame(records)
    base["title"] = base["title"].fillna("")
    base["_title_norm"] = base["title"].map(normalize_text)
    base = base[base["_title_norm"].str.len() >= min_title_len]
    base = base.drop_duplicates(subset=["naId"], keep="first").reset_index(drop=True)
    n_after_exact = len(base)

    for th in thresholds:
        kept, dropped = dedup_near(base.copy(), th)
        rows.append(
            {
                "parameter": "dedup_similarity",
                "value": th,
                "n_analyzed": int(len(kept)),
                "n_dropped": len(dropped),
                "pct_dropped": round(100.0 * len(dropped) / n_after_exact, 2)
                if n_after_exact else 0.0,
            }
        )
    return rows, n_after_exact


# ------------------------------------------------------------------
#  (2) 정답 구성 규칙
# ------------------------------------------------------------------
def gold_variants(annot, coder_a="coder_a", coder_b="coder_b"):
    """
    네 가지 규칙을 비교한다.
      agreement  — 두 코더 합치 건만 (기본값, 보수적)
      coder_a    — 코더 A 판정을 정답으로
      coder_b    — 코더 B 판정을 정답으로
      union      — 한 명이라도 관련이라 했으면 관련 (회수율 중시)
    """
    agree = annot[coder_a] == annot[coder_b]

    out = {}
    g = annot[agree].copy()
    g["gold"] = g[coder_a].astype(int)
    out["agreement"] = g

    for name, col in (("coder_a", coder_a), ("coder_b", coder_b)):
        g = annot.copy()
        g["gold"] = g[col].astype(int)
        out[name] = g

    g = annot.copy()
    g["gold"] = ((g[coder_a] == 1) | (g[coder_b] == 1)).astype(int)
    out["union"] = g

    return out


def sweep_gold_rules(rankings, annot, k):
    rows = []
    winners = {}
    for rule, gold in gold_variants(annot).items():
        scores = {}
        for method, r in rankings.items():
            res = evaluate_once(r, gold, [k])[k]
            scores[method] = res["ndcg"]
            rows.append(
                {
                    "parameter": "gold_rule",
                    "value": rule,
                    "method": method,
                    "n_gold": int(len(gold)),
                    "n_relevant": int(gold["gold"].sum()),
                    f"ndcg_at_{k}": round(res["ndcg"], 4),
                    f"precision_at_{k}": round(res["precision"], 4),
                    f"recall_at_{k}": round(res["recall"], 4),
                }
            )
        winners[rule] = max(scores, key=scores.get) if scores else None
    return rows, winners


# ------------------------------------------------------------------
def main(raw_paths, ranking_paths, annot_path, out_table, out_raw,
         thresholds, min_title_len, k, log_path):
    for p in (out_table, out_raw, log_path):
        os.makedirs(os.path.dirname(p), exist_ok=True)

    annot = pd.read_csv(annot_path)
    rankings = {}
    for path in ranking_paths:
        r = pd.read_parquet(path)
        rankings[r["method"].iloc[0]] = r

    dedup_rows, n_after_exact = sweep_dedup(raw_paths, thresholds, min_title_len)
    gold_rows, winners = sweep_gold_rules(rankings, annot, k)

    pd.DataFrame(dedup_rows + gold_rows).to_csv(out_table, index=False)

    # 규칙을 바꿔도 우세한 방법이 그대로인가?
    distinct = {w for w in winners.values() if w}
    stable = len(distinct) <= 1

    n_vals = [r["n_analyzed"] for r in dedup_rows]
    raw = {
        "dedup_thresholds": thresholds,
        "dedup_n_analyzed": {str(r["value"]): r["n_analyzed"] for r in dedup_rows},
        "dedup_n_range": [int(min(n_vals)), int(max(n_vals))] if n_vals else [0, 0],
        "dedup_spread_pct": (
            round(100.0 * (max(n_vals) - min(n_vals)) / n_after_exact, 2)
            if n_after_exact and n_vals else 0.0
        ),
        "gold_rules": list(winners),
        "gold_rule_winners": winners,
        "conclusion_stable_across_gold_rules": stable,
        "k": k,
    }
    with open(out_raw, "w", encoding="utf-8") as fh:
        json.dump(raw, fh, ensure_ascii=False, indent=2)

    msg = (f"[sensitivity] dedup N 범위={raw['dedup_n_range']} "
           f"(전체의 {raw['dedup_spread_pct']}%p), "
           f"정답규칙별 우세방법={winners}, 안정={stable}")
    with open(log_path, "w", encoding="utf-8") as log:
        print(msg, file=log)
    print(msg)


if __name__ == "__main__":
    try:
        smk = snakemake  # noqa: F821
    except NameError:
        sys.exit("Snakemake 컨텍스트에서 실행하세요.")

    main(
        raw_paths=list(smk.input.raw),
        ranking_paths=list(smk.input.rankings),
        annot_path=smk.input.annotations,
        out_table=smk.output.table,
        out_raw=smk.output.raw,
        thresholds=list(smk.params.thresholds),
        min_title_len=int(smk.params.min_title_len),
        k=int(smk.params.k),
        log_path=smk.log[0],
    )
