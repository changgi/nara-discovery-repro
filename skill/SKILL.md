---
name: nara-discovery-repro
description: NARA 발굴 재현 파이프라인(nara-discovery-repro)에서 수치를 다시 만들거나, 발굴 방법·지표·임계값을 바꾸거나, 재현성 검증·품질 하네스·대시보드를 갱신할 때 쓴다. 기록 발굴 논문의 정량 지표 재생성, stats.json 키 추가, golden 스냅샷 갱신, "이 숫자를 다시 만들어 달라"는 요청에 이 절차를 따른다.
---

# nara-discovery-repro 스킬

이 저장소의 계약은 하나다. **원고·대시보드의 숫자는 `results/final/stats.json` 에서만 온다.**
숫자가 틀렸다고 원고를 고치지 않는다. 파이프라인을 고치고 다시 돌린다.

## 0. 절대 규칙

1. 원고(`manuscript/index.qmd`)에 숫자를 직접 쓰지 않는다. `{python} S("키")` 만 쓴다.
2. 새 수치가 필요하면 `workflow/scripts/collect_stats.py` 의 `build_stats()` 에 키를 추가한다.
3. `config/config.yaml` 밖에서 값을 바꾸지 않는다(코드에 상수로 박지 않는다).
4. `golden/stats.golden.json` 은 **의도한 변경일 때만** 갱신하고, 갱신 사유를 CHANGELOG에 남긴다.
5. 커밋 전에 `python harness/check.py --with-tests` 가 통과해야 한다.

## 1. 실행

```bash
python scripts/reproduce.py --jobs 4        # Snakemake 있으면 Snakemake
python scripts/reproduce.py --engine mini   # 없으면 같은 DAG 직접 실행
python scripts/reproduce.py --online        # NARA API 실수집 (NARA_API_KEY)
```

`results/final/repro_manifest.json` 에 시드·설정 해시·커밋·패키지 버전·산출물 sha256 이 남는다.
이 파일이 "이 숫자가 어느 실행에서 나왔는가"의 답이다.

## 2. 검증

```bash
python scripts/verify_repro.py        # golden 대조 + 불변식 → PASS/FAIL
python -m pytest -q                   # 52건
python harness/check.py --with-tests  # H1~H7
python harness/check.py --rerun       # H8 결정성(2회 실행, 느림)
```

실패했을 때 판단 순서:

| 증상 | 먼저 볼 것 | 처치 |
| --- | --- | --- |
| `ci_contains_point` FAIL | `results/interim/eval_raw.json` 의 `ci_unit` | `evaluate.ci_unit` 이 `query` 인지 확인 |
| `corpus_balance` FAIL | `clean_report.json` | 제거 사유 3종의 합이 맞는지 |
| 값 불일치(diffs) | diff 목록 | **의도한 변경인가?** 아니면 되돌린다 |
| 값 불일치가 seed/환경 때문 | manifest 의 패키지 버전 | 버전 고정 또는 `golden` 갱신 + CHANGELOG |

의도한 변경이면:

```bash
python scripts/reproduce.py --skip-run --update-golden
python scripts/verify_repro.py
```

## 3. 새 발굴 방법 추가

1. `workflow/scripts/run_discovery.py` 에 `vectorize_<방법>()` 을 추가하고 `main()` 의 분기에 연결한다.
2. `config/config.yaml` 의 `discovery.methods` 에 이름을 넣는다(융합 대상이면 `fusion` 도 확인).
3. `Snakefile` 은 패턴 규칙이라 수정할 필요가 없다(`results/interim/ranking_<방법>.parquet`).
4. 대시보드 라벨을 `docs/index.html` 의 `LABELS`/`COLORS` 에 추가한다(수치 아님, 표기만).
5. `python scripts/reproduce.py && python scripts/verify_repro.py` → diff 를 확인하고,
   의도한 변화면 golden 갱신 + CHANGELOG.
6. `tests/test_ranking.py` 에 성질 테스트를 하나 더한다(정확값보다 성질: 순서 보존·스케일 불변·결정성).

## 4. 지표 추가 (MAP, MRR 등)

1. `evaluate.py` 의 `metrics_at_k()` 또는 `per_query_metrics()` 옆에 계산을 넣는다.
2. `collect_stats.py` 의 메서드 루프(`for metric in (...)`)에 지표명을 추가한다.
3. `docs/index.html` 은 `per_k[k][metric]` 을 그대로 읽으므로 이름만 맞추면 화면에 붙는다.
4. 불변식(`verify_repro.invariants`)에 범위 검사를 추가한다 — 0~1 밖이면 FAIL.

## 5. 판정 늘리기 (쿼리·코더)

- 쿼리: `config` 의 `nara.queries` 에 추가 → `pool.depth` 로 판정 작업량이 결정된다.
  `pool_report.json` 의 `est_minutes_per_coder` 로 실제 부담을 먼저 확인한다.
- 코더 3인 이상: `config` 의 `irr.coders` 를 늘리고, `irr.py` 의
  `krippendorff_alpha_matrix()` 를 쓴다(2인 전용 함수와 값이 같음은 테스트로 고정).
- `data/annotations/annotations.csv` 는 `record_id,query_id,coder_a,coder_b[,adjudicated]` 계약을 지킨다.

## 6. 대시보드 갱신

```bash
python scripts/build_dashboard.py        # docs/data.json
python scripts/make_og.py                # docs/og.png (선택)
```

페이지는 `docs/data.json` 을 `fetch` 로 읽는다. 화면에 숫자를 하드코딩하지 않는다.
배포 전 검사:

```bash
python harness/check.py                  # H6: 단일 h1·viewport·footer·OG·파비콘·reduced-motion
# 실브라우저 감사(1920/390): design-17 100.0 A+ 기준
```

## 7. 보고 형식

작업을 마치면 다음을 남긴다.

```
실행: engine=<snakemake|mini> · <초>s · 시드 <seed> · 설정 <hash> · 커밋 <sha>
검증: verify PASS/FAIL (불일치 n · 누락 n · 불변식 5/5)
하네스: H1~H7 PASS (n/n 체크)
변경: <파일:줄> — <왜> (근거 수치)
golden: 갱신함/안 함 (갱신 사유)
```

## 8. 하지 말 것

- 원고에 숫자를 손으로 넣어 렌더를 통과시키기.
- golden 을 "일단" 갱신해 초록불 만들기.
- 판정 문서 단위 재표집으로 되돌리기(구간이 점추정을 벗어난다).
- `results/`·`logs/` 를 커밋하기(생성물).
- `.github/workflows/*.yml` 을 이 저장소에 추가하기(권한 정책상 푸시 불가).
