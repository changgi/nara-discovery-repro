#!/usr/bin/env python3
"""품질 하네스 — 이 저장소가 '재현 가능한 연구 소프트웨어'로 성립하는지 검사한다.

왜 파이프라인과 따로 두는가
  파이프라인은 숫자를 만든다. 하네스는 그 숫자·산출물·문서·페이지가 서로
  어긋나지 않는지를 본다. 둘을 섞으면 "돌았다"가 "맞다"를 대신하게 된다.

게이트
  H1 환경      필수 패키지가 실제로 import 되는가
  H2 산출물    stats.json·표·그림·대시보드 데이터가 있는가
  H3 스키마    stats.json 필수 키, 표의 필수 열이 있는가
  H4 재현성    golden 과 수치가 같은가 (+ 정합성 불변식)
  H5 원고 정합 원고가 부르는 통계 키가 모두 stats.json 에 있는가
  H6 페이지    docs/index.html 이 배포 기준(단일 h1·viewport·footer·OG·파비콘·
               reduced-motion·절대 URL)을 지키는가
  H7 테스트    pytest 가 통과하는가 (--with-tests)
  H8 결정성    두 번 실행해도 통계가 같은가 (--rerun, 느림)

사용
  python harness/check.py                     # H1~H6
  python harness/check.py --with-tests        # + H7
  python harness/check.py --rerun             # + H8 (파이프라인 2회 실행)
  python harness/check.py --json out.json

종료코드: 0 전부 통과 / 1 실패 있음 / 2 실행 불가
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

REQUIRED_PACKAGES = ["numpy", "pandas", "sklearn", "matplotlib", "pyarrow", "yaml"]

REQUIRED_STATS = [
    "corpus_n_collected", "corpus_n_analyzed", "corpus_retention_pct",
    "gold_n_annotated", "gold_n_resolved", "gold_n_relevant", "gold_n_queries",
    "eval_primary_k", "eval_bootstrap_n", "eval_ci_level", "eval_ci_unit",
    "lexical_ndcg_at_k", "embedding_ndcg_at_k", "rrf_ndcg_at_k",
    "irr_cohen_kappa", "irr_krippendorff_alpha", "irr_gwet_ac1",
    "pool_n", "sens_dedup_n_range", "sens_gold_rules",
]

REQUIRED_COLUMNS = {
    "results/tables/tab01_metrics.csv": {"method", "k", "metric", "value", "ci_lo", "ci_hi"},
    "results/tables/tab02_irr.csv": {"scope", "metric", "value"},
    "results/tables/tab03_sensitivity.csv": {"parameter", "value", "method"},
    "results/tables/judging_pool.csv": {"query_id", "record_id", "display_order"},
}


class Gate:
    def __init__(self, name: str, title: str):
        self.name, self.title = name, title
        self.checks: list[dict] = []

    def add(self, ok: bool, detail: str):
        self.checks.append({"ok": bool(ok), "detail": detail})
        return ok

    @property
    def ok(self) -> bool:
        return all(c["ok"] for c in self.checks)

    def as_dict(self) -> dict:
        return {"gate": self.name, "title": self.title, "ok": self.ok,
                "checks": self.checks}


def h1_environment() -> Gate:
    g = Gate("H1", "환경")
    import importlib

    for name in REQUIRED_PACKAGES:
        try:
            mod = importlib.import_module(name)
            version = getattr(mod, "__version__", "?")
            g.add(True, f"{name} {version}")
        except Exception as exc:  # noqa: BLE001
            g.add(False, f"{name} import 실패: {exc.__class__.__name__}")
    g.add(sys.version_info >= (3, 9), f"python {sys.version.split()[0]}")
    return g


def h2_artifacts() -> Gate:
    g = Gate("H2", "산출물")
    for rel in ("results/final/stats.json", "results/final/stats_manifest.md",
                "results/tables/tab01_metrics.csv", "results/tables/tab02_irr.csv",
                "results/tables/tab03_sensitivity.csv", "results/tables/judging_pool.csv",
                "results/figures/fig01_recall_curve.png",
                "results/figures/fig02_method_comparison.png",
                "docs/data.json", "docs/index.html"):
        path = ROOT / rel
        g.add(path.exists(), f"{rel}{'' if path.exists() else ' 없음'}")
    return g


def h3_schema() -> Gate:
    g = Gate("H3", "스키마")
    stats_path = ROOT / "results/final/stats.json"
    if not stats_path.exists():
        g.add(False, "stats.json 없음")
        return g
    stats = json.loads(stats_path.read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED_STATS if k not in stats]
    g.add(not missing, "필수 통계 키 " + (f"{len(REQUIRED_STATS)}개 모두 있음"
                                         if not missing else f"누락 {missing}"))
    for rel, cols in REQUIRED_COLUMNS.items():
        path = ROOT / rel
        if not path.exists():
            g.add(False, f"{rel} 없음")
            continue
        header = path.read_text(encoding="utf-8").splitlines()[0]
        have = {c.strip() for c in header.split(",")}
        g.add(cols <= have, f"{Path(rel).name} 열 {sorted(cols - have) or 'ok'}")
    data = ROOT / "docs/data.json"
    if data.exists():
        payload = json.loads(data.read_text(encoding="utf-8"))
        g.add(bool(payload.get("evaluation", {}).get("methods")),
              "data.json 방법 시리즈")
    return g


def h4_reproducibility() -> Gate:
    g = Gate("H4", "재현성")
    try:
        from verify_repro import compare
    except Exception as exc:  # noqa: BLE001
        g.add(False, f"verify_repro import 실패: {exc}")
        return g
    stats_path = ROOT / "results/final/stats.json"
    golden_path = ROOT / "golden/stats.golden.json"
    if not stats_path.exists() or not golden_path.exists():
        g.add(False, "stats.json 또는 golden 없음")
        return g
    result = compare(json.loads(stats_path.read_text(encoding="utf-8")),
                     json.loads(golden_path.read_text(encoding="utf-8")))
    g.add(not result["diffs"], f"golden 대조: 불일치 {len(result['diffs'])}건")
    g.add(not result["missing"], f"누락 키 {len(result['missing'])}건")
    for check in result["invariants"]:
        g.add(check["ok"], f"{check['name']}: {check['detail']}")
    return g


KEY_PATTERNS = [
    re.compile(r'S\(\s*"([a-zA-Z0-9_]+)"'),
    re.compile(r'STATS\[\s*"([a-zA-Z0-9_]+)"\s*\]'),
]


def h5_manuscript() -> Gate:
    g = Gate("H5", "원고 정합")
    qmd = ROOT / "manuscript/index.qmd"
    stats_path = ROOT / "results/final/stats.json"
    if not qmd.exists() or not stats_path.exists():
        g.add(False, "index.qmd 또는 stats.json 없음")
        return g
    text = qmd.read_text(encoding="utf-8")
    stats = json.loads(stats_path.read_text(encoding="utf-8"))
    referenced = set()
    for pattern in KEY_PATTERNS:
        referenced |= set(pattern.findall(text))
    unknown = sorted(k for k in referenced if k not in stats)
    g.add(not unknown, f"원고가 부르는 키 {len(referenced)}개 중 미정의 "
                       f"{unknown if unknown else '0'}")
    g.add("stats.json" in text, "원고가 stats.json 경유를 명시")
    return g


def h6_page() -> Gate:
    g = Gate("H6", "페이지")
    path = ROOT / "docs/index.html"
    if not path.exists():
        g.add(False, "docs/index.html 없음")
        return g
    html = path.read_text(encoding="utf-8")
    checks = [
        ("단일 h1", len(re.findall(r"<h1[\s>]", html)) == 1),
        ("viewport", 'name="viewport"' in html),
        ("lang=ko", 'lang="ko"' in html),
        ("footer", "<footer" in html),
        ("og:image 절대 URL", bool(re.search(r'property="og:image"\s+content="https://', html))),
        ("og:image:width", 'og:image:width' in html),
        ("canonical", 'rel="canonical"' in html),
        ("favicon 단일 접두사", bool(re.search(r'rel="icon"[^>]*href="data:image/svg\+xml,', html))
         and html.count("data:image/svg+xml,data:image") == 0),
        ("theme-color", 'name="theme-color"' in html),
        ("reduced-motion", "prefers-reduced-motion" in html),
        ("overflow-x clip 가드", "overflow-x:clip" in html.replace(" ", "")),
        ("transition:all 금지", "transition:all" not in html.replace(" ", "")),
        ("lang 별 지표 라벨 없음(플레이스홀더)", "TODO" not in html),
    ]
    for title, ok in checks:
        g.add(ok, title)
    return g


def h7_tests() -> Gate:
    g = Gate("H7", "테스트")
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"],
                          cwd=ROOT, capture_output=True, text=True)
    tail = (proc.stdout or proc.stderr).strip().splitlines()[-1:]
    g.add(proc.returncode == 0, f"pytest {tail[0] if tail else proc.returncode}")
    return g


def h8_determinism() -> Gate:
    g = Gate("H8", "결정성")
    from reproduce import MANIFEST  # noqa: F401  (경로 상수 재사용)
    import hashlib
    import subprocess as sp

    def stats_hash() -> str:
        path = ROOT / "results/final/stats.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload.pop("_provenance", None)
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    before = stats_hash()
    proc = sp.run([sys.executable, "scripts/mini_runner.py"], cwd=ROOT,
                  capture_output=True, text=True)
    if proc.returncode != 0:
        g.add(False, f"재실행 실패: {proc.stderr.strip().splitlines()[-1:]}")
        return g
    after = stats_hash()
    g.add(before == after, f"재실행 통계 해시 {before[:12]} → {after[:12]}")
    return g


def main(argv=None):
    ap = argparse.ArgumentParser(description="NARA 재현 파이프라인 품질 하네스")
    ap.add_argument("--with-tests", action="store_true", help="H7 pytest 포함")
    ap.add_argument("--rerun", action="store_true", help="H8 결정성(파이프라인 재실행)")
    ap.add_argument("--json", default="", help="결과 JSON 경로")
    args = ap.parse_args(argv)

    gates = [h1_environment(), h2_artifacts(), h3_schema(), h4_reproducibility(),
             h5_manuscript(), h6_page()]
    if args.with_tests:
        gates.append(h7_tests())
    if args.rerun:
        gates.append(h8_determinism())

    print("\n=== 재현 파이프라인 품질 하네스 ===")
    for gate in gates:
        mark = "PASS" if gate.ok else "FAIL"
        print(f"[{mark}] {gate.name} {gate.title}")
        for check in gate.checks:
            if not check["ok"]:
                print(f"       - {check['detail']}")
    failed = [g for g in gates if not g.ok]
    passed = sum(1 for g in gates for c in g.checks if c["ok"])
    total = sum(len(g.checks) for g in gates)

    report = {
        "gates": [g.as_dict() for g in gates],
        "ok": not failed,
        "checks_passed": passed,
        "checks_total": total,
        "failed_gates": [g.name for g in failed],
    }
    if args.json:
        out = ROOT / args.json
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n리포트: {out.relative_to(ROOT)}")
    print(f"\n결과: {passed}/{total} 체크 통과 · 게이트 "
          f"{len(gates) - len(failed)}/{len(gates)} · "
          f"{'PASS' if not failed else 'FAIL ' + ','.join(g.name for g in failed)}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
