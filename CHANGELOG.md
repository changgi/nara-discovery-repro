# 변경 이력

## v1.0.0 — 2026-12-08 · 프로젝트화

Claude 세션(2026-07-29, `8d43f194`)에서 회수한 Snakemake 11규칙 + Quarto 원고를
독립 저장소로 승격했다.

### 추가
- `scripts/reproduce.py` — 실행 + 실행 증거(manifest: 시드·설정 해시·커밋·패키지·산출물 sha256).
- `scripts/mini_runner.py` — Snakemake 없이 같은 DAG를 실행하는 러너(폐쇄망 대응).
- `scripts/verify_repro.py` — golden 대조 + 정합성 불변식 5종, PASS/FAIL 리포트.
- `scripts/build_dashboard.py` + `docs/` — GitHub Pages 대시보드(data.json 단일 소스).
- `scripts/make_og.py` — 공유 카드 1200×630.
- `harness/check.py` — 품질 하네스 H1~H8.
- `skill/SKILL.md` — 작업 절차 고정.
- `golden/stats.golden.json` — 수치 96키 고정 스냅샷.
- Snakefile 규칙 4개: `fuse`(RRF) · `pool`(depth-k 판정 풀) · `sensitivity`(임계값·정답 규칙) · `dashboard`.
- 테스트 52건(계수 손계산·RRF 성질·스키마 계약·정합성 역방향·산출물 계약).

### 수정
- **신뢰구간 재표집 단위**: 판정 문서 → 쿼리(토픽) 부트스트랩.
  구 방식은 표본마다 정답 수(분모)가 달라져 `lexical recall@20` 구간 하한 0.472 >
  점추정 0.378 처럼 구간이 점추정을 벗어났다. `evaluate.ci_unit` 으로 선택 가능하며 기본은 `query`.
- **근사 중복 블로킹**: `(첫 글자, 길이//10)` → 첫 글자 블록 + 길이 창 슬라이딩.
  길이가 10자 이상 차이나는 중복을 비교조차 하지 못하던 누락을 없앴다.
- `collect_stats.py` 가 민감도·판정 풀 요약을 stats.json 에 포함.
- 원고: 재표집 단위·거칢 표시, 융합 방법, 판정 풀, 민감도 절 추가. `reference-doc` 의존 제거.
- 대시보드 문구: 구간이 0을 포함할 때 "차이 없음"이 아니라 "방향을 정할 수 없음"으로 고정.

### 검증
- `verify_repro.py` PASS(96키, 불일치 0, 불변식 5/5).
- `pytest` 52 passed.
- `harness/check.py` H1~H7 통과.
- 대시보드 design-17 100.0 A+ · UI Craft strict 100.0 A+ (1920/390 넘침 0, 콘솔 오류 0).
