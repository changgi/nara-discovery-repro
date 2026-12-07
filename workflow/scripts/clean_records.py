"""
2단계: 정제.

- 공백·대소문자·구두점 정규화
- 최소 길이 미만 제목 제거
- naId 완전 중복 제거
- 제목 문자 3-gram 자카드 기반 근사 중복 제거

정제 과정에서 몇 건이 왜 빠졌는지는 clean_report.json 에 전부 남는다.
논문 표 1의 "수집 N → 분석 N" 수치는 이 파일에서만 나온다.
"""

import json
import os
import re
import sys
from collections import defaultdict

import pandas as pd

PUNCT = re.compile(r"[^\w\s]", flags=re.UNICODE)
SPACE = re.compile(r"\s+")


def normalize_text(s):
    if not isinstance(s, str):
        return ""
    s = PUNCT.sub(" ", s.lower())
    return SPACE.sub(" ", s).strip()


def char_ngrams(s, n=3):
    s = s.replace(" ", "")
    if len(s) < n:
        return {s} if s else set()
    return {s[i:i + n] for i in range(len(s) - n + 1)}


def jaccard(a, b):
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


def dedup_near(df, threshold, length_window=1.6):
    """근사 중복 제거 — 첫 글자 블록 + 길이 창 슬라이딩 비교.

    블로킹 키를 (첫 글자, 길이버킷)으로 고정하면 길이가 10자 이상 차이 나는
    중복을 비교조차 하지 못한다. 그래서 첫 글자로만 묶고, 블록을 길이순으로
    정렬한 뒤 길이 비율이 length_window 안에 있는 쌍만 비교한다.
    비교 쌍이 줄어드는 효과는 그대로면서(전량 O(n^2) 회피) 누락이 없다.
    """
    keep, dropped = [], []
    blocks = defaultdict(list)
    for idx, row in df.iterrows():
        norm = row["_title_norm"]
        blocks[norm[:1]].append((idx, norm, char_ngrams(norm)))

    drop_idx = set()
    for _, members in blocks.items():
        members.sort(key=lambda t: len(t[1]))
        for i in range(len(members)):
            idx_i, norm_i, ng_i = members[i]
            if idx_i in drop_idx:
                continue
            for j in range(i + 1, len(members)):
                idx_j, norm_j, ng_j = members[j]
                if len(norm_j) > len(norm_i) * length_window + 4:
                    break           # 길이 창을 벗어나면 뒤쪽은 더 볼 필요 없다
                if idx_j in drop_idx:
                    continue
                sim = jaccard(ng_i, ng_j)
                if sim >= threshold:
                    drop_idx.add(idx_j)
                    dropped.append(
                        {"kept": int(idx_i), "dropped": int(idx_j),
                         "similarity": round(sim, 4)}
                    )

    keep = [i for i in df.index if i not in drop_idx]
    return df.loc[keep], dropped


def main(in_paths, out_records, out_report, cfg, log_path):
    for p in (out_records, out_report, log_path):
        os.makedirs(os.path.dirname(p), exist_ok=True)

    rows = []
    per_query = defaultdict(int)
    for path in in_paths:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    rec = json.loads(line)
                    rows.append(rec)
                    per_query[rec.get("_query_id", "?")] += 1

    n_collected = len(rows)
    df = pd.DataFrame(rows)

    # --- 정규화 -------------------------------------------------
    df["title"] = df["title"].fillna("")
    df["description"] = df["description"].fillna("")
    df["_title_norm"] = df["title"].map(normalize_text)
    df["_desc_norm"] = df["description"].map(normalize_text)
    df["_text"] = (df["_title_norm"] + " " + df["_desc_norm"]).str.strip()

    # --- 필터 ---------------------------------------------------
    too_short = df["_title_norm"].str.len() < cfg["min_title_len"]
    n_too_short = int(too_short.sum())
    df = df[~too_short]

    n_before_exact = len(df)
    df = df.drop_duplicates(subset=["naId"], keep="first").reset_index(drop=True)
    n_exact_dup = n_before_exact - len(df)

    df, dropped_pairs = dedup_near(df, cfg["dedup_similarity"])
    df = df.reset_index(drop=True)
    n_near_dup = len(dropped_pairs)

    if cfg.get("drop_empty_description"):
        before = len(df)
        df = df[df["_desc_norm"].str.len() > 0].reset_index(drop=True)
        n_empty_desc = before - len(df)
    else:
        n_empty_desc = 0

    df.to_parquet(out_records, index=False)

    report = {
        "n_collected": n_collected,
        "n_per_query": dict(per_query),
        "n_dropped_short_title": n_too_short,
        "n_dropped_exact_duplicate": n_exact_dup,
        "n_dropped_near_duplicate": n_near_dup,
        "n_dropped_empty_description": n_empty_desc,
        "n_analyzed": int(len(df)),
        "dedup_threshold": cfg["dedup_similarity"],
        "near_duplicate_pairs": dropped_pairs[:200],  # 감사를 위한 표본
    }
    with open(out_report, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    msg = (f"[clean] collected={n_collected} -> analyzed={len(df)} "
           f"(short={n_too_short}, exact={n_exact_dup}, near={n_near_dup})")
    with open(log_path, "w", encoding="utf-8") as log:
        print(msg, file=log)
    print(msg)


if __name__ == "__main__":
    try:
        smk = snakemake  # noqa: F821
    except NameError:
        sys.exit("Snakemake 컨텍스트에서 실행하세요.")

    main(
        in_paths=list(smk.input),
        out_records=smk.output.records,
        out_report=smk.output.report,
        cfg=dict(smk.params.cfg),
        log_path=smk.log[0],
    )
