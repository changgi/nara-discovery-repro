# =============================================================
#  NARA AI Discovery — Snakemake 워크플로
#
#  실행:
#    snakemake -n                 # DAG 미리보기(dry-run)
#    snakemake -c4                # 4코어로 전체 실행
#    snakemake -c4 render         # 원고까지 렌더
#    snakemake --dag | dot -Tpdf > dag.pdf
#
#  Snakemake 를 설치할 수 없는 환경(폐쇄망·공공기관 단말)에서는
#  같은 DAG 를 그대로 실행하는 대체 러너를 쓴다:
#    python scripts/mini_runner.py --jobs 4
#
#  원칙: 원고의 모든 수치는 results/final/stats.json 을 경유한다.
#        스크립트가 숫자를 직접 원고에 쓰는 경로는 존재하지 않는다.
# =============================================================

import os

configfile: "config/config.yaml"

RAW      = config["paths"]["raw"]
INTERIM  = config["paths"]["interim"]
FINAL    = config["paths"]["final"]
FIGURES  = config["paths"]["figures"]
TABLES   = config["paths"]["tables"]

QUERY_IDS = [q["id"] for q in config["nara"]["queries"]]
METHODS   = config["discovery"]["methods"]
OFFLINE   = bool(config["project"]["offline"])

FUSION    = config.get("fusion", {})
FUSE_ON   = bool(FUSION.get("enabled", True))
FUSE_NAME = FUSION.get("name", "rrf")
ALL_METHODS = METHODS + ([FUSE_NAME] if FUSE_ON else [])

POOL_DEPTH = int(config.get("pool", {}).get("depth", max(config["discovery"]["top_k"])))


# -------------------------------------------------------------
#  최종 산출물
# -------------------------------------------------------------
rule all:
    input:
        f"{FINAL}/stats.json",
        f"{FINAL}/stats_manifest.md",
        f"{FIGURES}/fig01_recall_curve.png",
        f"{FIGURES}/fig02_method_comparison.png",
        f"{TABLES}/tab01_metrics.csv",
        f"{TABLES}/tab02_irr.csv",
        f"{TABLES}/tab03_sensitivity.csv",
        f"{TABLES}/judging_pool.csv",
        f"{INTERIM}/pool_report.json",
        "docs/data.json",


# -------------------------------------------------------------
#  0. 오프라인 검증용 합성 데이터
#     실데이터 사용 시 project.offline=false 로 두면 이 룰은 사용되지 않는다.
# -------------------------------------------------------------
rule make_fixtures:
    output:
        corpus = "data/fixtures/nara_sample.json",
        annot  = "data/annotations/annotations.csv",
    params:
        seed = config["project"]["seed"],
        cfg  = lambda w: config["fixture"],
    log:
        "logs/make_fixtures.log",
    script:
        "workflow/scripts/make_fixtures.py"


# -------------------------------------------------------------
#  1. 수집 — NARA Catalog API v2
# -------------------------------------------------------------
rule fetch:
    input:
        fixture = "data/fixtures/nara_sample.json" if OFFLINE else [],
    output:
        f"{RAW}/{{query_id}}.jsonl",
    params:
        query   = lambda w: next(q for q in config["nara"]["queries"] if q["id"] == w.query_id),
        api     = config["nara"],
        offline = OFFLINE,
    log:
        "logs/fetch_{query_id}.log",
    retries: 2
    script:
        "workflow/scripts/fetch_nara.py"


# -------------------------------------------------------------
#  2. 정제 — 정규화 · 결측 처리 · 근사 중복 제거
# -------------------------------------------------------------
rule clean:
    input:
        expand(f"{RAW}/{{query_id}}.jsonl", query_id=QUERY_IDS),
    output:
        records = f"{INTERIM}/records.parquet",
        report  = f"{INTERIM}/clean_report.json",
    params:
        cfg = config["clean"],
    log:
        "logs/clean.log",
    script:
        "workflow/scripts/clean_records.py"


# -------------------------------------------------------------
#  3. 발굴 — 방법별 랭킹 산출
# -------------------------------------------------------------
rule discover:
    input:
        records = f"{INTERIM}/records.parquet",
    output:
        ranking = f"{INTERIM}/ranking_{{method}}.parquet",
    params:
        method  = lambda w: w.method,
        cfg     = config["discovery"],
        queries = config["nara"]["queries"],
        seed    = config["project"]["seed"],
    log:
        "logs/discover_{method}.log",
    threads: 2
    script:
        "workflow/scripts/run_discovery.py"


# -------------------------------------------------------------
#  3.5 랭킹 융합 — Reciprocal Rank Fusion
#     어휘 기반(TF-IDF)과 의미 기반(임베딩)은 서로 다른 것을 놓친다.
#     둘을 순위 기준으로 합친 결과를 별도 방법으로 함께 평가한다.
# -------------------------------------------------------------
rule fuse:
    input:
        rankings = expand(f"{INTERIM}/ranking_{{method}}.parquet", method=METHODS),
    output:
        ranking = f"{INTERIM}/fused/{FUSE_NAME}.parquet",
    params:
        name    = FUSE_NAME,
        inputs  = METHODS,
        rrf_k   = FUSION.get("rrf_k", 60),
    log:
        "logs/fuse.log",
    script:
        "workflow/scripts/fuse_rankings.py"


# -------------------------------------------------------------
#  3.7 판정 풀 — depth-k 풀링 (감사용 대장 + 코더별 블라인드 판정표)
# -------------------------------------------------------------
rule pool:
    input:
        rankings = expand(
            f"{INTERIM}/ranking_{{method}}.parquet", method=METHODS
        ) + ([f"{INTERIM}/fused/{FUSE_NAME}.parquet"] if FUSE_ON else []),
        records  = f"{INTERIM}/records.parquet",
    output:
        pool   = f"{TABLES}/judging_pool.csv",
        report = f"{INTERIM}/pool_report.json",
    params:
        coder_dir = f"{INTERIM}/judging",
        depth     = POOL_DEPTH,
        coders    = config["irr"]["coders"],
        seed      = config["project"]["seed"],
    log:
        "logs/pool.log",
    script:
        "workflow/scripts/build_pool.py"


# -------------------------------------------------------------
#  4. 평가 — P@k · R@k · nDCG@k + 쿼리 부트스트랩 신뢰구간
# -------------------------------------------------------------
rule evaluate:
    input:
        rankings    = expand(
            f"{INTERIM}/ranking_{{method}}.parquet", method=METHODS
        ) + ([f"{INTERIM}/fused/{FUSE_NAME}.parquet"] if FUSE_ON else []),
        annotations = "data/annotations/annotations.csv",
    output:
        metrics = f"{TABLES}/tab01_metrics.csv",
        raw     = f"{INTERIM}/eval_raw.json",
    params:
        methods = ALL_METHODS,
        cfg     = config["evaluate"],
        top_k   = config["discovery"]["top_k"],
        seed    = config["project"]["seed"],
    log:
        "logs/evaluate.log",
    script:
        "workflow/scripts/evaluate.py"


# -------------------------------------------------------------
#  5. 코더 간 신뢰도 — Cohen κ · Krippendorff α · Gwet AC1
# -------------------------------------------------------------
rule irr:
    input:
        annotations = "data/annotations/annotations.csv",
    output:
        table = f"{TABLES}/tab02_irr.csv",
        raw   = f"{INTERIM}/irr_raw.json",
    params:
        cfg  = config["irr"],
        seed = config["project"]["seed"],
        boot = config["evaluate"]["bootstrap_n"],
    log:
        "logs/irr.log",
    script:
        "workflow/scripts/irr.py"


# -------------------------------------------------------------
#  8. 민감도 — 중복 임계값 · 정답 구성 규칙을 바꿔도 결론이 서는가
# -------------------------------------------------------------
rule sensitivity:
    input:
        raw      = expand(f"{RAW}/{{query_id}}.jsonl", query_id=QUERY_IDS),
        rankings = expand(
            f"{INTERIM}/ranking_{{method}}.parquet", method=METHODS
        ) + ([f"{INTERIM}/fused/{FUSE_NAME}.parquet"] if FUSE_ON else []),
        annotations = "data/annotations/annotations.csv",
    output:
        table = f"{TABLES}/tab03_sensitivity.csv",
        raw   = f"{INTERIM}/sensitivity_raw.json",
    params:
        thresholds = config["sensitivity"]["dedup_thresholds"],
        min_title_len = config["clean"]["min_title_len"],
        k = config["evaluate"]["primary_k"],
    log:
        "logs/sensitivity.log",
    script:
        "workflow/scripts/sensitivity.py"


# -------------------------------------------------------------
#  6. 그림
# -------------------------------------------------------------
rule figures:
    input:
        eval_raw = f"{INTERIM}/eval_raw.json",
        metrics  = f"{TABLES}/tab01_metrics.csv",
    output:
        fig1 = f"{FIGURES}/fig01_recall_curve.png",
        fig2 = f"{FIGURES}/fig02_method_comparison.png",
    params:
        top_k = config["discovery"]["top_k"],
    log:
        "logs/figures.log",
    script:
        "workflow/scripts/make_figures.py"


# -------------------------------------------------------------
#  7. 통계 집계 — 원고가 참조하는 단일 진입점
# -------------------------------------------------------------
rule collect_stats:
    input:
        clean_report = f"{INTERIM}/clean_report.json",
        eval_raw     = f"{INTERIM}/eval_raw.json",
        irr_raw      = f"{INTERIM}/irr_raw.json",
        sens_raw     = f"{INTERIM}/sensitivity_raw.json",
        pool_report  = f"{INTERIM}/pool_report.json",
    output:
        stats    = f"{FINAL}/stats.json",
        manifest = f"{FINAL}/stats_manifest.md",
    params:
        cfg = config,
    log:
        "logs/collect_stats.log",
    script:
        "workflow/scripts/collect_stats.py"


# -------------------------------------------------------------
#  7.5 원고 자산 스테이징 (Quarto 번들이 자기완결적이도록)
# -------------------------------------------------------------
rule stage_assets:
    input:
        figures = [f"{FIGURES}/fig01_recall_curve.png",
                   f"{FIGURES}/fig02_method_comparison.png"],
        tables  = [f"{TABLES}/tab01_metrics.csv",
                   f"{TABLES}/tab02_irr.csv",
                   f"{TABLES}/tab03_sensitivity.csv"],
        stats   = f"{FINAL}/stats.json",
    output:
        flag = "manuscript/_assets/STAGED.txt",
    params:
        out_dir = "manuscript/_assets",
    log:
        "logs/stage_assets.log",
    script:
        "workflow/scripts/stage_assets.py"


# -------------------------------------------------------------
#  8. 원고 렌더 (Quarto)
# -------------------------------------------------------------
rule render:
    input:
        stats = f"{FINAL}/stats.json",
        assets = "manuscript/_assets/STAGED.txt",
        fig1  = f"{FIGURES}/fig01_recall_curve.png",
        fig2  = f"{FIGURES}/fig02_method_comparison.png",
        tab1  = f"{TABLES}/tab01_metrics.csv",
        tab2  = f"{TABLES}/tab02_irr.csv",
        qmd   = "manuscript/index.qmd",
    output:
        directory("manuscript/_manuscript"),
    log:
        "logs/render.log",
    shell:
        "quarto render manuscript --to all > {log} 2>&1"


# -------------------------------------------------------------
#  9. 대시보드 — GitHub Pages 에 올릴 data.json + index.html 재생성
#     (감사 리포트·스크린샷은 scripts/build_dashboard.py 가 만든다)
# -------------------------------------------------------------
rule dashboard:
    input:
        stats = f"{FINAL}/stats.json",
        metrics = f"{TABLES}/tab01_metrics.csv",
        irr = f"{TABLES}/tab02_irr.csv",
        sensitivity = f"{TABLES}/tab03_sensitivity.csv",
        pool = f"{INTERIM}/pool_report.json",
    output:
        data = "docs/data.json",
    log:
        "logs/dashboard.log",
    shell:
        "python scripts/build_dashboard.py --stats {input.stats} "
        "--metrics {input.metrics} --irr {input.irr} "
        "--sensitivity {input.sensitivity} --pool {input.pool} "
        "--out docs/data.json > {log} 2>&1"


# -------------------------------------------------------------
#  유틸리티
# -------------------------------------------------------------
rule clean_all:
    shell:
        "rm -rf results logs manuscript/_manuscript manuscript/.quarto manuscript/_assets"
