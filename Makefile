# =============================================================
#  NARA 발굴 재현 파이프라인 — 한 줄 명령 모음
#
#    make            전체 실행 + 재현성 검증 + 품질 하네스
#    make run        파이프라인만 (Snakemake 있으면 Snakemake)
#    make run-mini   Snakemake 없이 같은 DAG
#    make verify     golden 대조
#    make test       pytest
#    make harness    품질 하네스(데이터·스키마·페이지·수치 정합)
#    make dashboard  docs/data.json + docs/index.html 재생성
#    make golden     현재 산출물을 새 기준으로 고정
#    make clean      생성물 제거
# =============================================================

PY ?= python3
JOBS ?= 4
SHELL := /bin/bash
export MPLBACKEND := Agg

.PHONY: all install run run-mini verify test harness dashboard golden clean render

all: run verify test harness

install:
	$(PY) -m pip install -r requirements.txt

run:
	$(PY) scripts/reproduce.py --jobs $(JOBS)

run-mini:
	$(PY) scripts/reproduce.py --engine mini

verify:
	$(PY) scripts/verify_repro.py

test:
	$(PY) -m pytest tests

harness:
	$(PY) harness/check.py --json results/final/harness_report.json

dashboard:
	$(PY) scripts/build_dashboard.py

golden:
	$(PY) scripts/reproduce.py --skip-run --update-golden

render:
	quarto render manuscript --to all

clean:
	rm -rf results logs docs/data.json manuscript/_manuscript manuscript/.quarto manuscript/_assets .snakemake
