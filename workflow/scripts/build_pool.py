"""
3.7단계: 판정 풀 구성 (depth-k pooling).

문제: 쿼리를 3개에서 10개로 늘리려면 판정 작업량이 3배가 된다.
      전수 판정은 애초에 불가능하고(수천 건), 무작위 표본은 관련 문서가
      희소해서 대부분 비관련만 걸린다.

해법: TREC 이래 정보검색 평가의 표준인 depth-k 풀링.
      각 방법의 상위 k건만 합집합으로 모아 그것만 판정한다.
      어떤 방법도 상위 k 밖의 문서로는 평가에서 이득을 볼 수 없으므로,
      비교 목적에는 이 풀만으로 충분하다.

한계도 분명하다. 풀에 들어오지 못한 관련 문서는 영원히 미판정으로 남는다.
따라서 회수율은 언제나 "풀 기준"이며, 새 방법을 나중에 추가하면
그 방법에만 유리한 문서가 풀에 없어 불리해질 수 있다(pool bias).
이 두 가지는 논문 한계 절에 명시해야 한다.

산출
  judging_pool.csv        — 전체 풀 (감사용, 어느 방법이 어느 순위로 넣었는지 포함)
  pool_<coder>.csv        — 코더별 판정 파일 (라벨 열 비어 있음)
  pool_report.json        — 풀 크기 · 방법별 기여 · 예상 작업량
"""

import json
import os
import sys

import numpy as np
import pandas as pd


def build_pool(rankings, depth):
    """각 방법 상위 depth 건의 합집합. 기여한 방법과 최선 순위를 함께 남긴다."""
    parts = []
    for method, df in rankings.items():
        top = df[df["rank"] <= depth][["query_id", "record_id", "rank"]].copy()
        top["method"] = method
        parts.append(top)

    merged = pd.concat(parts, ignore_index=True)

    pool = (
        merged.groupby(["query_id", "record_id"])
        .agg(
            best_rank=("rank", "min"),
            n_methods=("method", "nunique"),
            contributed_by=("method", lambda x: "+".join(sorted(set(x)))),
        )
        .reset_index()
    )
    return pool, merged


def attach_metadata(pool, records):
    meta_cols = ["naId", "title", "description", "recordGroup", "year",
                 "level", "catalogUrl"]
    meta = records[[c for c in meta_cols if c in records.columns]].copy()
    meta = meta.rename(columns={"naId": "record_id"})
    return pool.merge(meta, on="record_id", how="left")


def assign_order(pool, seed):
    """
    판정 순서를 쿼리 내에서 무작위화한다.

    순위 순서대로 보여주면 코더가 "앞쪽은 관련일 것"이라는 기대를 갖게 되어
    판정이 랭킹에 오염된다(position bias). 순서를 섞으면 코더는 어느 방법이
    어느 순위로 넣었는지 알 수 없다.
    """
    rng = np.random.default_rng(seed)
    out = []
    for qid, g in pool.groupby("query_id"):
        g = g.sample(frac=1.0, random_state=int(rng.integers(0, 2**31))).copy()
        g["display_order"] = np.arange(1, len(g) + 1)
        out.append(g)
    return pd.concat(out, ignore_index=True)


def main(ranking_paths, records_path, out_pool, out_coder_dir, out_report,
         depth, coders, seed, log_path):
    for p in (out_pool, out_report, log_path):
        os.makedirs(os.path.dirname(p), exist_ok=True)
    os.makedirs(out_coder_dir, exist_ok=True)

    rankings = {}
    for path in ranking_paths:
        df = pd.read_parquet(path)
        rankings[df["method"].iloc[0]] = df

    records = pd.read_parquet(records_path)

    pool, merged = build_pool(rankings, depth)
    pool = attach_metadata(pool, records)
    pool = assign_order(pool, seed)

    audit_cols = ["query_id", "record_id", "display_order", "best_rank",
                  "n_methods", "contributed_by", "title", "description",
                  "recordGroup", "year", "level", "catalogUrl"]
    pool[[c for c in audit_cols if c in pool.columns]].to_csv(
        out_pool, index=False)

    # 코더별 판정 파일 — 랭킹 정보는 빼고 준다(오염 방지)
    coder_cols = ["query_id", "record_id", "display_order", "title",
                  "description", "recordGroup", "year", "catalogUrl"]
    for coder in coders:
        blind = pool[[c for c in coder_cols if c in pool.columns]].copy()
        blind = blind.sort_values(["query_id", "display_order"])
        blind[coder] = ""          # 여기에 0/1 을 채운다
        blind["note"] = ""
        blind.to_csv(os.path.join(out_coder_dir, f"pool_{coder}.csv"),
                     index=False)

    # 방법별 고유 기여 — 어느 방법이 풀을 넓혔는가
    unique_contrib = {}
    for method in rankings:
        only = pool[pool["contributed_by"] == method]
        unique_contrib[method] = int(len(only))

    n_pool = int(len(pool))
    report = {
        "depth": depth,
        "methods": list(rankings),
        "n_queries": int(pool["query_id"].nunique()),
        "n_pool": n_pool,
        "n_pool_per_query": pool.groupby("query_id").size().to_dict(),
        "n_unique_contribution": unique_contrib,
        "overlap_rate": float((pool["n_methods"] > 1).mean()) if n_pool else 0.0,
        "coders": list(coders),
        "n_judgments_required": n_pool * len(coders),
        "est_minutes_per_coder": round(n_pool * 0.5, 1),  # 건당 30초 가정
        "seed": seed,
    }
    with open(out_report, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    msg = (f"[pool] depth={depth} 풀={n_pool}건 "
           f"(쿼리 {report['n_queries']}개), 중복률={report['overlap_rate']:.2f}, "
           f"코더당 약 {report['est_minutes_per_coder']}분")
    with open(log_path, "w", encoding="utf-8") as log:
        print(msg, file=log)
        print(f"방법별 고유 기여: {unique_contrib}", file=log)
    print(msg)


if __name__ == "__main__":
    try:
        smk = snakemake  # noqa: F821
    except NameError:
        sys.exit("Snakemake 컨텍스트에서 실행하세요.")

    main(
        ranking_paths=list(smk.input.rankings),
        records_path=smk.input.records,
        out_pool=smk.output.pool,
        out_coder_dir=smk.params.coder_dir,
        out_report=smk.output.report,
        depth=int(smk.params.depth),
        coders=list(smk.params.coders),
        seed=int(smk.params.seed),
        log_path=smk.log[0],
    )
