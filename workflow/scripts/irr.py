"""
5단계: 코더 간 신뢰도.

세 가지를 함께 보고한다.

  Cohen κ            — 관행적 기준값이지만 유병률(prevalence)이 치우치면 급락한다.
  Krippendorff α     — 결측·다중 코더로 확장 가능한 일반형.
  Gwet AC1           — 유병률 역설(kappa paradox)에 견고. 관련 문서가 희소한
                       아카이브 발굴 과제에서는 이 값을 함께 제시해야 방어된다.

세 값이 크게 어긋나면 그 자체가 보고할 사실이다. 유리한 하나만 고르지 않는다.
외부 라이브러리 대신 직접 구현한 이유는 심사자가 계산식을 눈으로 확인할 수 있게
하기 위함이며, tests/test_irr.py 에 문헌 예제 검증이 들어 있다.
"""

import json
import os
import sys

import numpy as np
import pandas as pd


# ------------------------------------------------------------------
def percent_agreement(a, b):
    return float(np.mean(a == b))


def cohen_kappa(a, b, categories=(0, 1)):
    n = len(a)
    if n == 0:
        return float("nan")
    po = percent_agreement(a, b)
    pe = 0.0
    for c in categories:
        pe += (np.mean(a == c)) * (np.mean(b == c))
    if np.isclose(pe, 1.0):
        return float("nan")
    return float((po - pe) / (1 - pe))


def gwet_ac1(a, b, categories=(0, 1)):
    n = len(a)
    if n == 0:
        return float("nan")
    po = percent_agreement(a, b)
    q = len(categories)
    pi = [(np.mean(a == c) + np.mean(b == c)) / 2 for c in categories]
    pe = sum(p * (1 - p) for p in pi) / (q - 1)
    if np.isclose(pe, 1.0):
        return float("nan")
    return float((po - pe) / (1 - pe))


def krippendorff_alpha(a, b, categories=(0, 1)):
    """명목 척도, 코더 2인, 결측 없음 가정의 일치행렬(coincidence matrix) 구현."""
    cats = list(categories)
    idx = {c: i for i, c in enumerate(cats)}
    q = len(cats)
    o = np.zeros((q, q), dtype=float)

    for x, y in zip(a, b):
        # 단위별 순서쌍 2개(정방향·역방향)를 (m_u - 1) = 1 로 나누어 누적
        o[idx[x], idx[y]] += 1.0
        o[idx[y], idx[x]] += 1.0

    n = o.sum()
    if n == 0:
        return float("nan")
    n_c = o.sum(axis=1)

    do = (n - np.trace(o)) / n
    de = (n_c.sum() ** 2 - (n_c ** 2).sum()) / (n * (n - 1))
    if np.isclose(de, 0.0):
        return float("nan")
    return float(1 - do / de)


def krippendorff_alpha_matrix(m, categories=None):
    """다중 코더·결측 허용 명목 α.

    m : (판정 단위 × 코더) 행렬. 결측은 np.nan.
    단위마다 코더 수가 달라도 되며, 2인 전용 함수와 같은 값을 낸다.
    코더를 3인 이상으로 늘릴 때 이 함수를 쓴다(README §8 확장 지점).
    """
    m = np.asarray(m, dtype=float)
    if categories is None:
        finite = m[~np.isnan(m)]
        categories = sorted({float(v) for v in finite})
    idx = {c: i for i, c in enumerate(categories)}
    q = len(categories)
    o = np.zeros((q, q), dtype=float)

    for row in m:
        obs = [v for v in row if not np.isnan(v)]
        mu = len(obs)
        if mu < 2:
            continue
        w = 1.0 / (mu - 1)
        for i, x in enumerate(obs):
            for j, y in enumerate(obs):
                if i == j:
                    continue
                o[idx[x], idx[y]] += w

    n = o.sum()
    if n == 0:
        return float("nan")
    n_c = o.sum(axis=1)
    do = (n - np.trace(o)) / n
    de = (n ** 2 - (n_c ** 2).sum()) / (n * (n - 1))
    if np.isclose(de, 0.0):
        return float("nan")
    return float(1 - do / de)


METRIC_FUNCS = {
    "percent_agreement": percent_agreement,
    "cohen_kappa": cohen_kappa,
    "krippendorff_alpha": krippendorff_alpha,
    "gwet_ac1": gwet_ac1,
}


# ------------------------------------------------------------------
def compute_all(a, b, metrics):
    return {m: float(METRIC_FUNCS[m](a, b)) for m in metrics}


def bootstrap_ci(a, b, metrics, n_boot, ci_level, rng):
    n = len(a)
    draws = {m: [] for m in metrics}
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        aa, bb = a[idx], b[idx]
        for m in metrics:
            val = METRIC_FUNCS[m](aa, bb)
            if not np.isnan(val):
                draws[m].append(val)

    alpha = (1 - ci_level) / 2
    out = {}
    for m, vals in draws.items():
        arr = np.asarray(vals)
        out[m] = {
            "lo": float(np.quantile(arr, alpha)) if arr.size else float("nan"),
            "hi": float(np.quantile(arr, 1 - alpha)) if arr.size else float("nan"),
            "n_valid": int(arr.size),
        }
    return out


# ------------------------------------------------------------------
def main(annot_path, out_table, out_raw, cfg, seed, n_boot, log_path):
    for p in (out_table, out_raw, log_path):
        os.makedirs(os.path.dirname(p), exist_ok=True)

    rng = np.random.default_rng(seed)
    annot = pd.read_csv(annot_path)
    ca, cb = cfg["coders"]
    metrics = ["percent_agreement"] + list(cfg["metrics"])

    a = annot[ca].to_numpy()
    b = annot[cb].to_numpy()

    overall = compute_all(a, b, metrics)
    overall_ci = bootstrap_ci(a, b, metrics, n_boot, 0.95, rng)

    rows = []
    for m in metrics:
        rows.append(
            {
                "scope": "overall",
                "query_id": "",
                "metric": m,
                "value": round(overall[m], 4),
                "ci_lo": round(overall_ci[m]["lo"], 4),
                "ci_hi": round(overall_ci[m]["hi"], 4),
                "n": len(a),
            }
        )

    per_query = {}
    for qid, g in annot.groupby("query_id"):
        ga, gb = g[ca].to_numpy(), g[cb].to_numpy()
        vals = compute_all(ga, gb, metrics)
        per_query[str(qid)] = {"n": int(len(g)), **vals}
        for m in metrics:
            rows.append(
                {
                    "scope": "query",
                    "query_id": qid,
                    "metric": m,
                    "value": round(vals[m], 4),
                    "ci_lo": "",
                    "ci_hi": "",
                    "n": len(g),
                }
            )

    pd.DataFrame(rows).to_csv(out_table, index=False)

    prevalence = float(np.mean(np.concatenate([a, b])))
    raw = {
        "n_units": int(len(a)),
        "coders": [ca, cb],
        "prevalence_positive": prevalence,
        "n_disagreements": int(np.sum(a != b)),
        "overall": overall,
        "overall_ci": overall_ci,
        "per_query": per_query,
        "bootstrap_n": n_boot,
    }
    with open(out_raw, "w", encoding="utf-8") as fh:
        json.dump(raw, fh, ensure_ascii=False, indent=2)

    msg = (f"[irr] n={len(a)} agree={overall['percent_agreement']:.3f} "
           f"kappa={overall.get('cohen_kappa', float('nan')):.3f} "
           f"AC1={overall.get('gwet_ac1', float('nan')):.3f} "
           f"prevalence={prevalence:.3f}")
    with open(log_path, "w", encoding="utf-8") as log:
        print(msg, file=log)
    print(msg)


if __name__ == "__main__":
    try:
        smk = snakemake  # noqa: F821
    except NameError:
        sys.exit("Snakemake 컨텍스트에서 실행하세요.")

    main(
        annot_path=smk.input.annotations,
        out_table=smk.output.table,
        out_raw=smk.output.raw,
        cfg=dict(smk.params.cfg),
        seed=int(smk.params.seed),
        n_boot=int(smk.params.boot),
        log_path=smk.log[0],
    )
