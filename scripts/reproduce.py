#!/usr/bin/env python3
"""한 명령으로 재현 실행 + 실행 증거(manifest) 남기기.

  python scripts/reproduce.py                    # 오프라인 fixture, 엔진 자동
  python scripts/reproduce.py --engine mini      # Snakemake 없이
  python scripts/reproduce.py --online           # 실데이터(NARA_API_KEY)
  python scripts/reproduce.py --verify           # 실행 직후 golden 대조까지
  python scripts/reproduce.py --update-golden    # 현재 실행을 새 기준으로 고정

산출
  results/final/repro_manifest.json
    - 무엇을(설정 해시·시드), 어떤 환경에서(python·패키지·git 커밋),
      어떤 엔진으로, 얼마나 걸려, 어떤 파일을(sha256) 만들었는가.
    - 심사자·동료가 "그 숫자가 어느 실행에서 나왔는가"를 되짚는 단일 증거다.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "golden" / "stats.golden.json"
MANIFEST = ROOT / "results" / "final" / "repro_manifest.json"

TRACKED = [
    "results/final/stats.json",
    "results/tables/tab01_metrics.csv",
    "results/tables/tab02_irr.csv",
    "results/tables/tab03_sensitivity.csv",
    "results/tables/judging_pool.csv",
    "results/interim/eval_raw.json",
    "results/interim/irr_raw.json",
    "results/interim/sensitivity_raw.json",
    "results/interim/pool_report.json",
    "results/figures/fig01_recall_curve.png",
    "results/figures/fig02_method_comparison.png",
    "docs/data.json",
]

PACKAGES = ["numpy", "pandas", "scikit-learn", "matplotlib", "pyarrow",
            "snakemake", "pyyaml"]


def sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT, stderr=subprocess.DEVNULL, text=True,
        ).strip()
    except Exception:
        return "unversioned"


def git_dirty() -> bool:
    try:
        out = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=ROOT,
            stderr=subprocess.DEVNULL, text=True,
        )
        return bool(out.strip())
    except Exception:
        return True


def package_versions() -> dict:
    from importlib.metadata import PackageNotFoundError, version

    out = {"python": platform.python_version(), "platform": platform.system()}
    for name in PACKAGES:
        try:
            out[name] = version(name)
        except PackageNotFoundError:
            out[name] = "not-installed"
    return out


def config_hash() -> str:
    path = ROOT / "config" / "config.yaml"
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def run_engine(engine: str, online: bool, jobs: int) -> tuple[str, int]:
    has_snakemake = shutil.which("snakemake") is not None
    if engine == "auto":
        engine = "snakemake" if has_snakemake else "mini"
    if engine == "snakemake" and not has_snakemake:
        print("[reproduce] snakemake 가 없어 mini 러너로 전환합니다.", file=sys.stderr)
        engine = "mini"

    if engine == "snakemake":
        cmd = ["snakemake", "-c", str(jobs), "--nolock", "--printshellcmds"]
        if online:
            cmd += ["--config", "project_offline=false"]
        t0 = time.time()
        code = subprocess.call(cmd, cwd=ROOT)
        return engine, code if code else int(time.time() - t0)

    cmd = [sys.executable, str(ROOT / "scripts/mini_runner.py")]
    if online:
        cmd.append("--online")
    t0 = time.time()
    code = subprocess.call(cmd, cwd=ROOT)
    return engine, code if code else int(time.time() - t0)


def write_manifest(engine: str, seconds: float, online: bool, extra: dict) -> dict:
    stats_path = ROOT / "results/final/stats.json"
    stats = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else {}
    manifest = {
        "schema": "nara-repro/manifest@1",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "engine": engine,
        "online": online,
        "seconds": round(seconds, 2),
        "seed": (stats.get("_provenance") or {}).get("seed"),
        "config_sha256_12": config_hash(),
        "git": {"commit": git_commit(), "dirty": git_dirty()},
        "environment": package_versions(),
        "outputs": {rel: sha256(ROOT / rel) for rel in TRACKED},
        "stats_keys": len([k for k in stats if not k.startswith("_")]),
        "stats_sha256": sha256(stats_path),
        **extra,
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    return manifest


def compare_golden() -> int:
    sys.path.insert(0, str(ROOT / "scripts"))
    from verify_repro import compare, write_report  # noqa: WPS433

    stats = json.loads((ROOT / "results/final/stats.json").read_text(encoding="utf-8"))
    result = compare(stats, json.loads(GOLDEN.read_text(encoding="utf-8")))
    write_report(result)
    return 0 if result["ok"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="재현 실행 + 증거 기록")
    ap.add_argument("--engine", choices=["auto", "snakemake", "mini"], default="auto")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--online", action="store_true", help="NARA API 실수집")
    ap.add_argument("--skip-run", action="store_true", help="실행 없이 증거만 다시 기록")
    ap.add_argument("--verify", action="store_true", help="golden 대조까지")
    ap.add_argument("--update-golden", action="store_true",
                    help="현재 산출물을 golden 기준으로 고정")
    args = ap.parse_args(argv)

    seconds, engine = 0.0, "skipped"
    if not args.skip_run:
        engine, seconds = run_engine(args.engine, args.online, args.jobs)
        if seconds > 60 * 60:
            print("[reproduce] 파이프라인이 실패했습니다.", file=sys.stderr)
            return 1

    manifest = write_manifest(engine, float(seconds), args.online,
                              {"verify": None})
    print(f"[reproduce] engine={engine} {manifest['seconds']}s "
          f"stats_sha256={(manifest['stats_sha256'] or '')[:12]}")

    if args.update_golden:
        stats = json.loads((ROOT / "results/final/stats.json").read_text(encoding="utf-8"))
        payload = {k: v for k, v in stats.items() if not k.startswith("_")}
        GOLDEN.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN.write_text(json.dumps(payload, ensure_ascii=False, indent=1,
                                     sort_keys=True), encoding="utf-8")
        print(f"[reproduce] golden 갱신: {GOLDEN.relative_to(ROOT)} "
              f"({len(payload)} keys)")

    if args.verify:
        code = compare_golden()
        manifest["verify"] = {"golden": str(GOLDEN.relative_to(ROOT)),
                              "ok": code == 0}
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                            encoding="utf-8")
        return code
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
