"""
7단계: 통계 집계.

이 스크립트의 산출물 stats.json 이 원고와 파이프라인 사이의 유일한 접점이다.
원고에서 필요한 수치가 여기 없다면 원고에 손으로 쓰는 것이 아니라
이 스크립트에 키를 추가하는 것이 규칙이다.

함께 남기는 것들
  - 설정 파일 해시 · 실행 시각 · git 커밋
  - 주요 패키지 버전
이 세 가지가 있어야 몇 달 뒤 "이 숫자가 어느 실행에서 나왔는지"를 되짚을 수 있다.
"""

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone


def fmt(value, digits=3):
    """원고 본문에 바로 넣을 문자열 표현."""
    if value is None:
        return "NA"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL, text=True,
        ).strip()
    except Exception:
        return "unversioned"


def package_versions():
    out = {"python": platform.python_version()}
    for name in ("numpy", "pandas", "scikit-learn", "matplotlib", "snakemake"):
        try:
            from importlib.metadata import version

            out[name] = version(name)
        except Exception:
            out[name] = "not-installed"
    return out


def config_hash(cfg):
    blob = json.dumps(cfg, sort_keys=True, ensure_ascii=False,
                      default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:12]


# ------------------------------------------------------------------
def build_stats(clean_report, eval_raw, irr_raw, cfg, sens_raw=None, pool_report=None):
    s = {}

    # ---- 코퍼스 ----
    s["corpus_n_collected"] = clean_report["n_collected"]
    s["corpus_n_analyzed"] = clean_report["n_analyzed"]
    s["corpus_n_exact_dup"] = clean_report["n_dropped_exact_duplicate"]
    s["corpus_n_near_dup"] = clean_report["n_dropped_near_duplicate"]
    s["corpus_n_short_title"] = clean_report["n_dropped_short_title"]
    s["corpus_dedup_threshold"] = clean_report["dedup_threshold"]
    s["corpus_retention_pct"] = (
        100.0 * clean_report["n_analyzed"] / clean_report["n_collected"]
        if clean_report["n_collected"] else 0.0
    )

    # ---- 판정 풀 ----
    s["gold_n_annotated"] = eval_raw["n_annotated"]
    s["gold_n_resolved"] = eval_raw["n_gold"]
    s["gold_n_unresolved"] = eval_raw["n_unresolved"]
    s["gold_n_relevant"] = eval_raw["n_relevant_gold"]
    s["gold_n_queries"] = eval_raw["n_queries"]
    s["gold_prevalence"] = (
        eval_raw["n_relevant_gold"] / eval_raw["n_gold"]
        if eval_raw["n_gold"] else 0.0
    )

    # ---- 성능 ----
    k = str(eval_raw["primary_k"])
    s["eval_primary_k"] = eval_raw["primary_k"]
    s["eval_bootstrap_n"] = eval_raw["bootstrap_n"]
    s["eval_ci_level"] = eval_raw["ci_level"]
    s["eval_ci_unit"] = eval_raw.get("ci_unit", "query")
    s["eval_ci_coarse"] = bool(eval_raw.get("ci_coarse", False))
    s["eval_n_methods"] = len(eval_raw["methods"])

    for method, res in eval_raw["methods"].items():
        s[f"{method}_backend"] = res["backend"]
        for metric in ("precision", "recall", "ndcg"):
            s[f"{method}_{metric}_at_k"] = res["point"][k][metric]
            s[f"{method}_{metric}_at_k_lo"] = res["ci"][k][metric]["lo"]
            s[f"{method}_{metric}_at_k_hi"] = res["ci"][k][metric]["hi"]
            s[f"{method}_{metric}_at_k_ci"] = (
                f"[{res['ci'][k][metric]['lo']:.3f}, "
                f"{res['ci'][k][metric]['hi']:.3f}]"
            )
        for kk in eval_raw["top_k"]:
            s[f"{method}_recall_at_{kk}"] = res["point"][str(kk)]["recall"]

    delta = eval_raw.get("paired_delta_ndcg")
    if delta:
        s["delta_ndcg_mean"] = delta["mean"]
        s["delta_ndcg_ci"] = f"[{delta['lo']:.3f}, {delta['hi']:.3f}]"
        s["delta_ndcg_excludes_zero"] = bool(delta["lo"] > 0 or delta["hi"] < 0)
        s["delta_ndcg_p_gt_zero"] = delta["p_gt_zero"]

    # ---- 신뢰도 ----
    s["irr_n_units"] = irr_raw["n_units"]
    s["irr_n_disagreements"] = irr_raw["n_disagreements"]
    s["irr_prevalence_positive"] = irr_raw["prevalence_positive"]
    for metric, value in irr_raw["overall"].items():
        s[f"irr_{metric}"] = value
        ci = irr_raw["overall_ci"].get(metric)
        if ci:
            s[f"irr_{metric}_ci"] = f"[{ci['lo']:.3f}, {ci['hi']:.3f}]"

    # ---- 판정 풀 (depth-k pooling) ----
    if pool_report:
        s["pool_depth"] = pool_report.get("depth")
        s["pool_n"] = pool_report.get("n_pool")
        s["pool_overlap_rate"] = pool_report.get("overlap_rate")
        s["pool_judgments_required"] = pool_report.get("n_judgments_required")
        s["pool_est_minutes_per_coder"] = pool_report.get("est_minutes_per_coder")

    # ---- 민감도 ----
    if sens_raw:
        s["sens_dedup_thresholds"] = ", ".join(str(t) for t in sens_raw.get("dedup_thresholds", []))
        s["sens_dedup_n_range"] = "-".join(str(n) for n in sens_raw.get("dedup_n_range", []))
        s["sens_dedup_spread_pct"] = sens_raw.get("dedup_spread_pct")
        s["sens_gold_rules"] = ", ".join(sens_raw.get("gold_rules", []))
        s["sens_conclusion_stable"] = bool(sens_raw.get("conclusion_stable_across_gold_rules"))

    # kappa 와 AC1 의 괴리는 그 자체가 보고 대상이다.
    if "cohen_kappa" in irr_raw["overall"] and "gwet_ac1" in irr_raw["overall"]:
        s["irr_kappa_ac1_gap"] = abs(
            irr_raw["overall"]["gwet_ac1"] - irr_raw["overall"]["cohen_kappa"]
        )

    # ---- 출처 정보 ----
    s["_provenance"] = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "config_sha256_12": config_hash(cfg),
        "seed": cfg["project"]["seed"],
        "offline_mode": cfg["project"]["offline"],
        "packages": package_versions(),
    }
    return s


def write_manifest(stats, path):
    lines = [
        "# stats.json 키 목록",
        "",
        "원고에서 인라인으로 참조할 수 있는 키의 전체 목록이다.",
        "`` `{python} S(\"키이름\")` `` 형태로 본문에 삽입한다.",
        "",
        "| 키 | 현재 값 |",
        "| --- | --- |",
    ]
    for key, value in stats.items():
        if key.startswith("_"):
            continue
        lines.append(f"| `{key}` | {fmt(value)} |")

    prov = stats["_provenance"]
    lines += [
        "",
        "## 실행 정보",
        "",
        f"- 생성 시각: {prov['generated_at']}",
        f"- git 커밋: `{prov['git_commit']}`",
        f"- 설정 해시: `{prov['config_sha256_12']}`",
        f"- 시드: {prov['seed']} / offline={prov['offline_mode']}",
        "",
    ]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def main(clean_path, eval_path, irr_path, out_stats, out_manifest, cfg, log_path,
         sens_path=None, pool_path=None):
    for p in (out_stats, out_manifest, log_path):
        os.makedirs(os.path.dirname(p), exist_ok=True)

    with open(clean_path, encoding="utf-8") as fh:
        clean_report = json.load(fh)
    with open(eval_path, encoding="utf-8") as fh:
        eval_raw = json.load(fh)
    with open(irr_path, encoding="utf-8") as fh:
        irr_raw = json.load(fh)

    sens_raw = None
    if sens_path and os.path.exists(sens_path):
        with open(sens_path, encoding="utf-8") as fh:
            sens_raw = json.load(fh)
    pool_report = None
    if pool_path and os.path.exists(pool_path):
        with open(pool_path, encoding="utf-8") as fh:
            pool_report = json.load(fh)

    stats = build_stats(clean_report, eval_raw, irr_raw, cfg,
                        sens_raw=sens_raw, pool_report=pool_report)

    with open(out_stats, "w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=2)
    write_manifest(stats, out_manifest)

    msg = f"[stats] {len(stats) - 1}개 키 생성 -> {out_stats}"
    with open(log_path, "w", encoding="utf-8") as log:
        print(msg, file=log)
    print(msg)


if __name__ == "__main__":
    try:
        smk = snakemake  # noqa: F821
    except NameError:
        sys.exit("Snakemake 컨텍스트에서 실행하세요.")

    def _opt(name):
        try:
            return getattr(smk.input, name)
        except (AttributeError, KeyError):
            return None

    main(
        clean_path=smk.input.clean_report,
        eval_path=smk.input.eval_raw,
        irr_path=smk.input.irr_raw,
        out_stats=smk.output.stats,
        out_manifest=smk.output.manifest,
        cfg=json.loads(json.dumps(dict(smk.params.cfg), default=str)),
        log_path=smk.log[0],
        sens_path=_opt("sens_raw"),
        pool_path=_opt("pool_report"),
    )
