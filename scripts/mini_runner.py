#!/usr/bin/env python3
"""Snakemake 없이 같은 DAG 를 실행하는 대체 러너.

왜 필요한가
  폐쇄망·공공기관 단말처럼 `pip install snakemake` 가 막힌 환경이 있다.
  그렇다고 재현이 불가능해서는 안 되므로, Snakefile 과 **같은 순서·같은 인자**로
  workflow/scripts/*.py 의 main() 을 직접 호출한다.

  두 러너의 산출물은 바이트 단위로 같아야 한다. `scripts/verify_repro.py` 가
  그것을 확인한다(고정 스냅샷 golden/stats.golden.json 대조).

사용
  python scripts/mini_runner.py                 # 오프라인 fixture 로 전체 실행
  python scripts/mini_runner.py --online        # NARA API 실수집(키 필요)
  python scripts/mini_runner.py --only clean,evaluate
  python scripts/mini_runner.py --list
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "workflow" / "scripts"
sys.path.insert(0, str(SCRIPTS))

try:
    import yaml
except ImportError:  # PyYAML 이 없으면 아주 단순한 로더로 대체한다
    yaml = None


def load_config(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if yaml is not None:
        return yaml.safe_load(text)
    raise SystemExit("PyYAML 이 필요합니다: pip install pyyaml")


def mod(name: str):
    return importlib.import_module(name)


class Runner:
    def __init__(self, cfg: dict, online: bool):
        self.cfg = cfg
        self.online = online
        self.paths = cfg["paths"]
        self.queries = cfg["nara"]["queries"]
        self.methods = cfg["discovery"]["methods"]
        self.fusion = cfg.get("fusion", {})
        self.fuse_on = bool(self.fusion.get("enabled", True))
        self.fuse_name = self.fusion.get("name", "rrf")
        self.all_methods = self.methods + ([self.fuse_name] if self.fuse_on else [])
        self.depth = int(cfg.get("pool", {}).get("depth")
                         or max(cfg["discovery"]["top_k"]))
        self.done: list[str] = []

    # ---- 경로 도우미 ----
    def p(self, key: str, name: str) -> str:
        return str(ROOT / self.paths[key] / name)

    def raw(self, qid: str) -> str:
        return self.p("raw", f"{qid}.jsonl")

    def ranking(self, method: str, fused: bool = False) -> str:
        if fused:
            return self.p("interim", f"fused/{method}.parquet")
        return self.p("interim", f"ranking_{method}.parquet")

    # ---- 단계 ----
    def fixtures(self):
        m = mod("make_fixtures")
        m.main(
            str(ROOT / "data/fixtures/nara_sample.json"),
            str(ROOT / "data/annotations/annotations.csv"),
            int(self.cfg["project"]["seed"]),
            dict(self.cfg["fixture"]),
        )

    def fetch(self):
        m = mod("fetch_nara")
        fixture = str(ROOT / "data/fixtures/nara_sample.json")
        for q in self.queries:
            m.main(
                query=dict(q),
                api=dict(self.cfg["nara"]),
                offline=not self.online,
                fixture_path=fixture,
                out_path=self.raw(q["id"]),
                log_path=str(ROOT / "logs" / f"fetch_{q['id']}.log"),
            )

    def clean(self):
        m = mod("clean_records")
        m.main(
            [self.raw(q["id"]) for q in self.queries],
            self.p("interim", "records.parquet"),
            self.p("interim", "clean_report.json"),
            dict(self.cfg["clean"]),
            str(ROOT / "logs/clean.log"),
        )

    def discover(self):
        m = mod("run_discovery")
        for method in self.methods:
            m.main(
                records_path=self.p("interim", "records.parquet"),
                out_path=self.ranking(method),
                method=method,
                cfg=dict(self.cfg["discovery"]),
                queries=[dict(q) for q in self.queries],
                seed=int(self.cfg["project"]["seed"]),
                log_path=str(ROOT / "logs" / f"discover_{method}.log"),
            )

    def fuse(self):
        if not self.fuse_on:
            return
        m = mod("fuse_rankings")
        m.main(
            ranking_paths=[self.ranking(x) for x in self.methods],
            out_path=self.ranking(self.fuse_name, fused=True),
            name=self.fuse_name,
            inputs=list(self.methods),
            rrf_k=int(self.fusion.get("rrf_k", 60)),
            log_path=str(ROOT / "logs/fuse.log"),
        )

    def pool(self):
        m = mod("build_pool")
        m.main(
            ranking_paths=[self.ranking(x) for x in self.methods]
            + ([self.ranking(self.fuse_name, fused=True)] if self.fuse_on else []),
            records_path=self.p("interim", "records.parquet"),
            out_pool=self.p("tables", "judging_pool.csv"),
            out_coder_dir=self.p("interim", "judging"),
            out_report=self.p("interim", "pool_report.json"),
            depth=self.depth,
            coders=list(self.cfg["irr"]["coders"]),
            seed=int(self.cfg["project"]["seed"]),
            log_path=str(ROOT / "logs/pool.log"),
        )

    def evaluate(self):
        m = mod("evaluate")
        m.main(
            ranking_paths=[self.ranking(x) for x in self.methods]
            + ([self.ranking(self.fuse_name, fused=True)] if self.fuse_on else []),
            annot_path=str(ROOT / "data/annotations/annotations.csv"),
            out_metrics=self.p("tables", "tab01_metrics.csv"),
            out_raw=self.p("interim", "eval_raw.json"),
            methods=list(self.all_methods),
            cfg=dict(self.cfg["evaluate"]),
            top_k=list(self.cfg["discovery"]["top_k"]),
            seed=int(self.cfg["project"]["seed"]),
            log_path=str(ROOT / "logs/evaluate.log"),
        )

    def irr(self):
        m = mod("irr")
        m.main(
            annot_path=str(ROOT / "data/annotations/annotations.csv"),
            out_table=self.p("tables", "tab02_irr.csv"),
            out_raw=self.p("interim", "irr_raw.json"),
            cfg=dict(self.cfg["irr"]),
            seed=int(self.cfg["project"]["seed"]),
            n_boot=int(self.cfg["evaluate"]["bootstrap_n"]),
            log_path=str(ROOT / "logs/irr.log"),
        )

    def sensitivity(self):
        m = mod("sensitivity")
        m.main(
            raw_paths=[self.raw(q["id"]) for q in self.queries],
            ranking_paths=[self.ranking(x) for x in self.methods]
            + ([self.ranking(self.fuse_name, fused=True)] if self.fuse_on else []),
            annot_path=str(ROOT / "data/annotations/annotations.csv"),
            out_table=self.p("tables", "tab03_sensitivity.csv"),
            out_raw=self.p("interim", "sensitivity_raw.json"),
            thresholds=list(self.cfg["sensitivity"]["dedup_thresholds"]),
            min_title_len=int(self.cfg["clean"]["min_title_len"]),
            k=int(self.cfg["evaluate"]["primary_k"]),
            log_path=str(ROOT / "logs/sensitivity.log"),
        )

    def figures(self):
        m = mod("make_figures")
        m.main(
            eval_raw_path=self.p("interim", "eval_raw.json"),
            out_fig1=self.p("figures", "fig01_recall_curve.png"),
            out_fig2=self.p("figures", "fig02_method_comparison.png"),
            top_k=list(self.cfg["discovery"]["top_k"]),
            log_path=str(ROOT / "logs/figures.log"),
        )

    def stats(self):
        m = mod("collect_stats")
        m.main(
            clean_path=self.p("interim", "clean_report.json"),
            eval_path=self.p("interim", "eval_raw.json"),
            irr_path=self.p("interim", "irr_raw.json"),
            out_stats=self.p("final", "stats.json"),
            out_manifest=self.p("final", "stats_manifest.md"),
            cfg=json.loads(json.dumps(self.cfg, default=str)),
            log_path=str(ROOT / "logs/collect_stats.log"),
            sens_path=self.p("interim", "sensitivity_raw.json"),
            pool_path=self.p("interim", "pool_report.json"),
        )

    def dashboard(self):
        import subprocess

        subprocess.run(
            [sys.executable, str(ROOT / "scripts/build_dashboard.py"),
             "--stats", self.p("final", "stats.json"),
             "--metrics", self.p("tables", "tab01_metrics.csv"),
             "--irr", self.p("tables", "tab02_irr.csv"),
             "--sensitivity", self.p("tables", "tab03_sensitivity.csv"),
             "--pool", self.p("interim", "pool_report.json"),
             "--out", str(ROOT / "docs/data.json")],
            check=True, cwd=ROOT,
        )

    def stage(self):
        m = mod("stage_assets")
        m.main(
            figures=[self.p("figures", "fig01_recall_curve.png"),
                     self.p("figures", "fig02_method_comparison.png")],
            tables=[self.p("tables", "tab01_metrics.csv"),
                    self.p("tables", "tab02_irr.csv"),
                    self.p("tables", "tab03_sensitivity.csv")],
            stats=self.p("final", "stats.json"),
            out_dir=str(ROOT / "manuscript/_assets"),
            log_path=str(ROOT / "logs/stage_assets.log"),
        )

    # ---- 순서 ----
    STAGES = ["fixtures", "fetch", "clean", "discover", "fuse", "pool",
              "evaluate", "irr", "sensitivity", "figures", "stats",
              "dashboard", "stage"]

    def run(self, only: list[str] | None = None):
        stages = only or self.STAGES
        for name in stages:
            if name not in self.STAGES:
                raise SystemExit(f"알 수 없는 단계: {name}")
            t0 = time.time()
            getattr(self, name)()
            self.done.append(name)
            print(f"[mini_runner] {name:10s} {time.time() - t0:6.1f}s")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Snakemake 없는 재현 러너")
    ap.add_argument("--config", default=str(ROOT / "config/config.yaml"))
    ap.add_argument("--online", action="store_true",
                    help="NARA API 실수집(기본은 fixture 오프라인)")
    ap.add_argument("--only", default="", help="쉼표로 구분한 단계만 실행")
    ap.add_argument("--list", action="store_true", help="단계 목록 출력")
    args = ap.parse_args(argv)

    if args.list:
        print("\n".join(Runner.STAGES))
        return 0

    cfg = load_config(Path(args.config))
    runner = Runner(cfg, online=args.online)
    for d in ("logs", "results/raw", "results/interim", "results/final",
              "results/figures", "results/tables", "docs"):
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    only = [s.strip() for s in args.only.split(",") if s.strip()] or None
    runner.run(only)
    return 0


if __name__ == "__main__":
    sys.exit(main())
