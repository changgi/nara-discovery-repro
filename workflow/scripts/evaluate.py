"""
4단계: 평가.

정답(gold) 구성 원칙
  - 두 코더가 일치하면 그 라벨을 채택
  - 불일치 건은 adjudicated 컬럼이 있으면 그 값을, 없으면 평가에서 제외
  - 제외 건수는 반드시 보고한다(eval_raw.json 의 n_unresolved)

지표
  P@k, R@k, nDCG@k  — 판정 풀(judged pool) 한정
  신뢰구간          — 판정된 레코드를 복원추출하는 부트스트랩

주의: 판정 풀 밖의 레코드는 미판정이지 비관련이 아니다.
      따라서 R@k 는 "판정된 관련 문서 중 회수 비율"로만 해석해야 하며,
      원고에서도 그 범위로 서술해야 한다.
"""

import json
import os
import sys

import numpy as np
import pandas as pd


# ------------------------------------------------------------------
def build_gold(annot, coder_a="coder_a", coder_b="coder_b"):
    agree = annot[coder_a] == annot[coder_b]
    gold = annot.copy()
    gold["gold"] = np.where(agree, gold[coder_a], np.nan)

    if "adjudicated" in gold.columns:
        gold["gold"] = gold["gold"].fillna(gold["adjudicated"])

    n_unresolved = int(gold["gold"].isna().sum())
    gold = gold.dropna(subset=["gold"]).copy()
    gold["gold"] = gold["gold"].astype(int)
    return gold, n_unresolved


# ------------------------------------------------------------------
def dcg(rels):
    rels = np.asarray(rels, dtype=float)
    if rels.size == 0:
        return 0.0
    discounts = 1.0 / np.log2(np.arange(2, rels.size + 2))
    return float((rels * discounts).sum())


def metrics_at_k(ordered_rels, k, n_relevant_total):
    top = ordered_rels[:k]
    n_hit = float(np.sum(top))
    precision = n_hit / k if k else 0.0
    recall = n_hit / n_relevant_total if n_relevant_total else 0.0
    ideal = sorted(ordered_rels, reverse=True)[:k]
    denom = dcg(ideal)
    ndcg = dcg(top) / denom if denom > 0 else 0.0
    return precision, recall, ndcg


def per_query_metrics(ranking, gold, top_k):
    """쿼리별 지표. {query_id: {k: {"precision", "recall", "ndcg"}}}.

    지표는 쿼리 안에서 랭킹 순서대로 계산한다. 판정 풀 밖의 레코드는
    랭킹에 있어도 rel_map 에 없으므로 계산에 들어가지 않는다(=미판정).
    """
    out = {}
    for qid, g in gold.groupby("query_id"):
        rel_map = dict(zip(g["record_id"], g["gold"]))
        n_rel = int(np.sum(list(rel_map.values())))
        r = ranking[(ranking["query_id"] == qid)
                    & (ranking["record_id"].isin(rel_map))]
        if r.empty:
            out[qid] = {k: {"precision": 0.0, "recall": 0.0, "ndcg": 0.0}
                        for k in top_k}
            continue
        r = r.sort_values("rank", kind="stable")
        rels = r["record_id"].map(rel_map).to_numpy()
        out[qid] = {}
        for k in top_k:
            p, rc, nd = metrics_at_k(rels, k, n_rel)
            out[qid][k] = {"precision": p, "recall": rc, "ndcg": nd}
    return out


def mean_over(per_q, chosen, top_k):
    """선택된 쿼리 목록에 대한 지표 평균(매크로)."""
    out = {}
    for k in top_k:
        out[k] = {}
        for m in ("precision", "recall", "ndcg"):
            vals = [per_q[q][k][m] for q in chosen if q in per_q]
            out[k][m] = float(np.mean(vals)) if vals else 0.0
    return out


def evaluate_once(ranking, gold, top_k):
    """판정 풀로 제한한 랭킹에 대해 쿼리별 지표를 계산하고 매크로 평균한다."""
    per_q = per_query_metrics(ranking, gold, top_k)
    return mean_over(per_q, list(per_q), top_k)


def _judged_unit_bootstrap(ranking, gold, top_k, n_boot, ci_level, rng):
    """(구) 판정 문서 재표집. 비교·재현용으로만 남긴다.

    표본마다 정답 수(분모)가 달라져 재현율·정밀도에서 구간이 점추정을
    벗어나는 일이 생긴다(2026-12-08 실측: lexical recall@20 lo 0.472 >
    점추정 0.378). 기본 경로로 쓰지 않는다.
    """
    draws = {k: {"precision": [], "recall": [], "ndcg": []} for k in top_k}
    for _ in range(n_boot):
        parts = []
        for qid, g in gold.groupby("query_id"):
            idx = rng.integers(0, len(g), size=len(g))
            parts.append(g.iloc[idx])
        boot_gold = pd.concat(parts, ignore_index=True)
        boot_gold = boot_gold.drop_duplicates(subset=["query_id", "record_id"])
        res = evaluate_once(ranking, boot_gold, top_k)
        for k in top_k:
            for m in ("precision", "recall", "ndcg"):
                draws[k][m].append(res[k][m])
    alpha = (1 - ci_level) / 2
    return {
        k: {m: {"lo": float(np.quantile(v, alpha)),
                "hi": float(np.quantile(v, 1 - alpha)),
                "sd": float(np.std(v, ddof=1)) if len(v) > 1 else 0.0}
            for m, v in d.items()}
        for k, d in draws.items()
    }


def bootstrap(ranking, gold, top_k, n_boot, ci_level, rng, unit="query"):
    """재표집 신뢰구간.

    unit="query"        쿼리를 복원추출하고 표본마다 매크로 평균을 다시 계산한다.
                        지표가 '쿼리 평균의 평균'이므로 이 단위가 정합적이다(기본).
    unit="judged_unit"  판정 문서를 복원추출한다(구 방식, 편향 가능).
    """
    if unit == "judged_unit":
        return _judged_unit_bootstrap(ranking, gold, top_k, n_boot, ci_level, rng)

    per_q = per_query_metrics(ranking, gold, top_k)
    qids = list(per_q)
    if not qids:
        nan = {"lo": 0.0, "hi": 0.0, "sd": 0.0}
        return {k: {m: dict(nan) for m in ("precision", "recall", "ndcg")}
                for k in top_k}

    draws = {k: {"precision": [], "recall": [], "ndcg": []} for k in top_k}
    for _ in range(n_boot):
        chosen = [qids[i] for i in rng.integers(0, len(qids), size=len(qids))]
        res = mean_over(per_q, chosen, top_k)
        for k in top_k:
            for m in ("precision", "recall", "ndcg"):
                draws[k][m].append(res[k][m])

    alpha = (1 - ci_level) / 2
    ci = {}
    for k in top_k:
        ci[k] = {}
        for m, vals in draws[k].items():
            arr = np.asarray(vals)
            ci[k][m] = {
                "lo": float(np.quantile(arr, alpha)),
                "hi": float(np.quantile(arr, 1 - alpha)),
                "sd": float(arr.std(ddof=1)) if arr.size > 1 else 0.0,
            }
    return ci


def paired_delta(rank_a, rank_b, gold, k, n_boot, ci_level, rng, unit="query"):
    """두 방법의 nDCG@k 차이에 대한 대응 부트스트랩. 0을 포함하는지가 판단 근거."""
    pq_a = per_query_metrics(rank_a, gold, [k])
    pq_b = per_query_metrics(rank_b, gold, [k])
    qids = [q for q in pq_a if q in pq_b]
    point = (float(np.mean([pq_a[q][k]["ndcg"] for q in qids]))
             - float(np.mean([pq_b[q][k]["ndcg"] for q in qids]))) if qids else 0.0

    deltas = []
    for _ in range(n_boot):
        chosen = [qids[i] for i in rng.integers(0, len(qids), size=len(qids))]
        a = float(np.mean([pq_a[q][k]["ndcg"] for q in chosen]))
        b = float(np.mean([pq_b[q][k]["ndcg"] for q in chosen]))
        deltas.append(a - b)
    arr = np.asarray(deltas)
    alpha = (1 - ci_level) / 2
    return {
        "point": point,
        "mean": float(arr.mean()) if arr.size else 0.0,
        "lo": float(np.quantile(arr, alpha)) if arr.size else 0.0,
        "hi": float(np.quantile(arr, 1 - alpha)) if arr.size else 0.0,
        "p_gt_zero": float((arr > 0).mean()) if arr.size else 0.0,
    }


def main(ranking_paths, annot_path, out_metrics, out_raw,
         methods, cfg, top_k, seed, log_path):
    for p in (out_metrics, out_raw, log_path):
        os.makedirs(os.path.dirname(p), exist_ok=True)

    rng = np.random.default_rng(seed)
    annot = pd.read_csv(annot_path)
    gold, n_unresolved = build_gold(annot)

    rankings = {}
    for path in ranking_paths:
        r = pd.read_parquet(path)
        rankings[r["method"].iloc[0]] = r

    results, rows = {}, []
    for method, r in rankings.items():
        point = evaluate_once(r, gold, top_k)
        ci = bootstrap(r, gold, top_k, cfg["bootstrap_n"], cfg["ci_level"], rng,
                        unit=cfg.get("ci_unit", "query"))
        results[method] = {
            "backend": str(r["backend"].iloc[0]),
            "point": {str(k): v for k, v in point.items()},
            "ci": {str(k): v for k, v in ci.items()},
        }
        for k in top_k:
            for m in ("precision", "recall", "ndcg"):
                rows.append(
                    {
                        "method": method,
                        "k": k,
                        "metric": m,
                        "value": round(point[k][m], 4),
                        "ci_lo": round(ci[k][m]["lo"], 4),
                        "ci_hi": round(ci[k][m]["hi"], 4),
                    }
                )

    # 제안 방법 vs 베이스라인 대응 비교
    delta = None
    if "embedding" in rankings and "lexical" in rankings:
        delta = paired_delta(
            rankings["embedding"], rankings["lexical"], gold,
            cfg["primary_k"], min(cfg["bootstrap_n"], 1000),
            cfg["ci_level"], rng, unit=cfg.get("ci_unit", "query"),
        )

    pd.DataFrame(rows).to_csv(out_metrics, index=False)

    raw = {
        "n_annotated": int(len(annot)),
        "n_gold": int(len(gold)),
        "n_unresolved": n_unresolved,
        "n_relevant_gold": int(gold["gold"].sum()),
        "n_queries": int(gold["query_id"].nunique()),
        "primary_k": cfg["primary_k"],
        "top_k": top_k,
        "bootstrap_n": cfg["bootstrap_n"],
        "ci_level": cfg["ci_level"],
        "methods": results,
        "ci_unit": cfg.get("ci_unit", "query"),
        "ci_min_queries": cfg.get("ci_min_queries", 8),
        "ci_coarse": int(gold["query_id"].nunique()) < int(cfg.get("ci_min_queries", 8)),
        "per_query_ndcg_at_k": {
            m: {str(q): per_query_metrics(r, gold, [cfg["primary_k"]])[q][cfg["primary_k"]]["ndcg"]
                for q in gold["query_id"].unique()}
            for m, r in rankings.items()
        },
        "paired_delta_ndcg": delta,
    }
    with open(out_raw, "w", encoding="utf-8") as fh:
        json.dump(raw, fh, ensure_ascii=False, indent=2)

    msg = (f"[evaluate] gold={len(gold)} (unresolved={n_unresolved}) "
           f"methods={list(rankings)} primary_k={cfg['primary_k']}")
    with open(log_path, "w", encoding="utf-8") as log:
        print(msg, file=log)
    print(msg)


if __name__ == "__main__":
    try:
        smk = snakemake  # noqa: F821
    except NameError:
        sys.exit("Snakemake 컨텍스트에서 실행하세요.")

    main(
        ranking_paths=list(smk.input.rankings),
        annot_path=smk.input.annotations,
        out_metrics=smk.output.metrics,
        out_raw=smk.output.raw,
        methods=list(smk.params.methods),
        cfg=dict(smk.params.cfg),
        top_k=list(smk.params.top_k),
        seed=int(smk.params.seed),
        log_path=smk.log[0],
    )
