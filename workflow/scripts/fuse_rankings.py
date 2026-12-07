"""
3.5단계: 랭킹 융합 (Reciprocal Rank Fusion).

어휘 기반과 의미 기반은 서로 다른 것을 놓친다. BM25 는 표기가 다른 자료를
놓치고, 임베딩은 고유명사·문서번호처럼 정확 일치가 중요한 자료를 놓친다.
아카이브 발굴에서는 둘 다 치명적이므로 결합 결과를 함께 보고하는 것이 맞다.

    RRF(d) = Σ_i  1 / (k + rank_i(d))

점수를 직접 더하지 않고 순위만 쓰는 이유는, 스케일이 다른 점수를
정규화 없이 합치면 한쪽이 결과를 지배하기 때문이다. RRF 는 스케일에
무관하고 튜닝할 파라미터가 k 하나뿐이라 재현·설명이 쉽다.
"""

import os
import sys

import pandas as pd


def rrf(rankings, k=60):
    """
    rankings: {method: DataFrame(query_id, record_id, rank, ...)}
    반환: 융합된 랭킹 DataFrame
    """
    frames = []
    for method, df in rankings.items():
        f = df[["query_id", "record_id", "rank"]].copy()
        f["contrib"] = 1.0 / (k + f["rank"])
        f["source"] = method
        frames.append(f)

    merged = pd.concat(frames, ignore_index=True)
    fused = (
        merged.groupby(["query_id", "record_id"], as_index=False)["contrib"]
        .sum()
        .rename(columns={"contrib": "score"})
    )

    fused = fused.sort_values(
        ["query_id", "score", "record_id"], ascending=[True, False, True],
        kind="stable",
    )
    fused["rank"] = fused.groupby("query_id").cumcount() + 1
    return fused.reset_index(drop=True)


def main(ranking_paths, out_path, name, inputs, rrf_k, log_path):
    for p in (out_path, log_path):
        os.makedirs(os.path.dirname(p), exist_ok=True)

    rankings = {}
    for path in ranking_paths:
        df = pd.read_parquet(path)
        rankings[df["method"].iloc[0]] = df

    missing = [m for m in inputs if m not in rankings]
    if missing:
        raise KeyError(f"융합 입력 랭킹이 없습니다: {missing}")

    selected = {m: rankings[m] for m in inputs}
    fused = rrf(selected, k=rrf_k)
    fused["method"] = name
    fused["backend"] = f"rrf(k={rrf_k}) over {'+'.join(inputs)}"
    fused.to_parquet(out_path, index=False)

    msg = (f"[fuse:{name}] inputs={inputs} k={rrf_k} rows={len(fused)}")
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
        out_path=smk.output.ranking,
        name=smk.params.name,
        inputs=list(smk.params.inputs),
        rrf_k=int(smk.params.rrf_k),
        log_path=smk.log[0],
    )
