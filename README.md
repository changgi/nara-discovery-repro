# NARA 발굴 재현 파이프라인 · nara-discovery-repro

**논문의 모든 정량 수치를 한 줄로 다시 만든다.**
해외 소장 한국 기록 발굴 방법론(NARA Catalog API v2 · 어휘/임베딩/RRF · 코더 간 신뢰도)의
수집–정제–판정 풀–평가–민감도 전 과정을 Snakemake DAG 하나로 묶고, 결과를 고정
스냅샷과 대조해 **다르면 실패**하게 만든 재현 저장소입니다.

- 원칙: **원고에는 숫자를 쓰지 않는다.** 숫자는 `results/final/stats.json` 에서만 온다.
- 원칙: **돌았다 ≠ 맞다.** 파이프라인(수치 생성)과 하네스(정합성 검수)를 분리했다.
- 원칙: **폐쇄망에서도 재현된다.** Snakemake가 없으면 같은 DAG를 직접 실행하는 러너를 쓴다.

| 항목 | 값 |
| --- | --- |
| 실행 | `python scripts/reproduce.py --jobs 4` (약 60초, 오프라인 fixture) |
| 검증 | `python scripts/verify_repro.py` → PASS/FAIL · 불변식 5종 |
| 검수 | `python harness/check.py --with-tests` → 7게이트 |
| 시험 | `pytest` 52건 |
| 대시보드 | GitHub Pages 1쪽 — design-17 **100.0 A+** · UI Craft **100.0 A+** (1920/390 넘침 0, 콘솔 오류 0) |
| 라이선스 | MIT |

대시보드
- GitHub Pages: <https://changgi.github.io/nara-discovery-repro/>
- Vercel (무과금 prebuilt): <https://nara-discovery-repro.vercel.app/>

---

## 1. 왜 이 저장소가 따로 있는가

논문 원고(`korea-records-paper-v20`)에는 방법론이 있고, 실험 코드는 세션 안에만
있었습니다. 심사자가 "이 표의 숫자를 다시 만들어 달라"고 했을 때 돌릴 수 있는 것이
없으면 재현 패키지는 문서일 뿐입니다. 이 저장소는 그 빈칸을 채웁니다.

```
원고(korea-records-paper-v20)  ── 인용 ──▶  이 저장소의 stats.json
                                             ▲
        설정(config) → DAG → 스크립트 ───────┘
```

## 2. 구조

```
nara-discovery-repro/
├── Snakefile                     # 15개 규칙 · DAG의 단일 정의
├── config/config.yaml            # 조정 가능한 모든 값(시드·쿼리·임계값·융합)
├── workflow/scripts/             # 단계별 스크립트 13개(각각 Snakemake 없이도 main() 호출 가능)
│   ├── make_fixtures.py          #   0  오프라인 합성 코퍼스(스키마 계약의 기준)
│   ├── fetch_nara.py             #   1  NARA API v2 수집 / fixture 재생
│   ├── clean_records.py          #   2  정규화 · 3-gram 자카드 근사 중복 제거
│   ├── run_discovery.py          #   3  TF-IDF · 임베딩(해싱 대체) 랭킹
│   ├── fuse_rankings.py          #   3.5 Reciprocal Rank Fusion
│   ├── build_pool.py             #   3.7 depth-k 판정 풀 · 코더별 블라인드 판정표
│   ├── evaluate.py               #   4  P@k · R@k · nDCG@k + 쿼리 부트스트랩
│   ├── irr.py                    #   5  κ · Krippendorff α · Gwet AC1 (다중 코더 일반형)
│   ├── sensitivity.py            #   8  임계값 · 정답 규칙 민감도
│   ├── make_figures.py           #   6  그림 2종
│   ├── collect_stats.py          #   7  stats.json — 원고와의 유일한 접점
│   └── stage_assets.py           #   7.5 Quarto 번들 자산 스테이징
├── scripts/
│   ├── reproduce.py              # 한 명령 실행 + 실행 증거(manifest)
│   ├── mini_runner.py            # Snakemake 없는 동일 DAG 러너
│   ├── verify_repro.py           # golden 대조 + 정합성 불변식
│   ├── build_dashboard.py        # docs/data.json 생성
│   └── make_og.py                # 공유 카드 1200×630
├── harness/check.py              # 품질 하네스 H1~H8
├── skill/SKILL.md                # Claude 스킬 — 이 파이프라인을 다루는 절차
├── golden/stats.golden.json      # 고정 스냅샷(수치 96키)
├── manuscript/                   # Quarto 원고 — 수치는 {python} S("키") 로만
├── docs/                         # GitHub Pages 대시보드(index.html + data.json + og.png)
└── tests/                        # pytest 52건
```

## 3. 5분 안에 재현하기

```bash
git clone https://github.com/changgi/nara-discovery-repro.git
cd nara-discovery-repro
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # snakemake 포함(full)
python scripts/reproduce.py --jobs 4     # 실행 + manifest
python scripts/verify_repro.py           # golden 대조 → PASS 여야 한다
python harness/check.py --with-tests     # 품질 하네스
```

Snakemake를 설치할 수 없는 환경:

```bash
pip install pandas numpy scikit-learn matplotlib pyarrow pyyaml
python scripts/reproduce.py --engine mini
```

실데이터(선택, API 키 필요):

```bash
export NARA_API_KEY='...'                # 발급: Catalog_API@nara.gov (월 10,000회)
# config/config.yaml 에서 project.offline: false, nara.queries 를 실제 조건으로
python scripts/reproduce.py --online
```

## 4. 재현성은 어떻게 보장되는가

| 장치 | 무엇을 막는가 |
| --- | --- |
| 단일 시드(`project.seed`) | 실행마다 난수가 달라지는 흔들림 |
| `golden/stats.golden.json` | 리팩터링이 조용히 수치를 바꾸는 일 |
| `repro_manifest.json` | "이 숫자가 어느 실행에서 나왔는가"를 잃는 일 |
| 정합성 불변식 | 구간이 점추정을 벗어나거나, 코퍼스 합이 안 맞는 리포트 |
| 두 러너(Snakemake / mini) | 도구가 없는 환경에서 재현 자체가 불가능해지는 일 |

`verify_repro.py` 가 검사하는 불변식:

1. `corpus_balance` — 수집 = 분석 + (짧은 제목 + 완전 중복 + 근사 중복)
2. `gold_subset` — 정답 채택 ≤ 판정 건수
3. `pool_covers_gold` — 판정 풀 ≥ 정답 건수
4. `ci_contains_point` — 모든 신뢰구간이 점추정을 포함
5. `recall_in_range` — 0 ≤ R ≤ 1

> **2026-12-08 수정 이력.** (1) 신뢰구간 재표집 단위를 판정 문서 → 쿼리(토픽)로
> 바로잡았습니다. 판정 문서를 재표집하면 표본마다 정답 수(분모)가 달라져
> `lexical recall@20` 구간 하한 0.472 > 점추정 0.378 처럼 **구간이 점추정을 벗어나는**
> 값이 나왔습니다. (2) 근사 중복 블로킹 키가 `(첫 글자, 길이//10)` 이라 길이가
> 10자 이상 차이나는 중복을 비교조차 하지 못했습니다. 첫 글자 블록 + 길이 창
> 슬라이딩으로 바꿔 누락을 없앴습니다. 둘 다 테스트로 고정했습니다.

## 5. 방법론상 유의점

- **회수율의 범위** — 판정 풀 내부 정의입니다. 미판정은 비관련이 아닙니다.
- **신뢰구간의 거칢** — 쿼리가 3개면 토픽 부트스트랩 구간은 매우 거칩니다.
  `eval_ci_coarse=true` 로 표시하고, 원고·대시보드 모두 "차이 없음"이 아니라
  "이 표본으로 방향을 정할 수 없음"으로 읽도록 문장을 고정했습니다.
- **신뢰도 계수 세 개** — 유병률 역설 때문에 κ 하나로 결론내지 않습니다.
- **임베딩 대체 경로** — 모델이 없으면 해싱+SVD 로 자동 전환되고 `*_backend` 에 남습니다.
- **민감도** — 정답 규칙을 바꾸면 우세 방법이 달라집니다(`sens_conclusion_stable=false`).
  이 사실을 숨기지 않고 결과로 보고합니다.

## 6. 품질 하네스

```bash
python harness/check.py --json results/final/harness_report.json          # H1~H6
python harness/check.py --with-tests                                      # + H7
python harness/check.py --rerun                                           # + H8 결정성(2회 실행)
```

| 게이트 | 내용 |
| --- | --- |
| H1 환경 | 필수 패키지 import, Python ≥ 3.9 |
| H2 산출물 | stats · 표 3종 · 판정 풀 · 그림 2종 · data.json · index.html |
| H3 스키마 | stats 필수 키 20종, 표별 필수 열 |
| H4 재현성 | golden 대조 + 불변식 |
| H5 원고 정합 | 원고가 부르는 통계 키가 모두 존재(없으면 렌더가 깨진다) |
| H6 페이지 | 단일 h1 · viewport · footer · OG 절대 URL · 파비콘 · reduced-motion |
| H7 테스트 | pytest |
| H8 결정성 | 두 번 실행해도 통계 동일 |

## 7. 대시보드

`docs/index.html` 은 `docs/data.json` 하나만 읽습니다. 화면에 손으로 쓴 숫자는 0개입니다.

- 코퍼스 선별 흐름, 판정 풀 규모, 방법별 nDCG(구간 포함), k 전환, 회수율 곡선,
  쿼리별 nDCG, 신뢰도 계수 4종 + 쿼리별, 민감도 표, 실행 출처(시드·설정 해시·커밋·패키지).
- 1920×1080 / 390×844 실브라우저 감사: 가로 넘침 0px, 콘솔·페이지 오류 0,
  design-17 **100.0 A+**, UI Craft(strict) **100.0 A+**.

## 8. 스킬

`skill/SKILL.md` — Claude가 이 저장소에서 작업할 때의 절차(실행·확장·검증·보고)를
고정한 문서입니다. 새 발굴 방법을 추가하거나 임계값을 바꿀 때 이 순서를 따릅니다.

## 9. 인용

```bibtex
@software{song2026nararepro,
  author  = {송창기},
  title   = {NARA 발굴 재현 파이프라인 (nara-discovery-repro)},
  year    = {2026},
  version = {1.0.0},
  url     = {https://github.com/changgi/nara-discovery-repro}
}
```

## 10. 연계

- 논문 v20: <https://github.com/changgi/korea-records-paper-v20>
- 43채널 통합검색 MCP: <https://korea.archives.ai.kr>
- 라이선스: MIT (`LICENSE`) · 데이터: NARA Catalog API v2 공개 메타데이터
