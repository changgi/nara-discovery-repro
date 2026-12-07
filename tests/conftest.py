"""pytest 공통 준비.

- workflow/scripts 를 import 경로에 넣는다(스크립트는 패키지가 아니라 스크립트다).
- 손계산 검증용 작은 표본을 fixture 로 제공한다.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workflow" / "scripts"))
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


@pytest.fixture
def pair():
    """일치 8건·불일치 2건, 관련 3건인 표본."""
    a = np.array([1, 1, 0, 0, 1, 0, 0, 0, 0, 0])
    b = np.array([1, 1, 0, 0, 0, 0, 0, 0, 0, 1])
    return a, b


@pytest.fixture
def rare_pair():
    """유병률 역설 확인용 — 일치율 0.9, 관련은 2건뿐."""
    a = np.array([1, 1] + [0] * 18)
    b = np.array([1, 0] + [0] * 17 + [1])
    return a, b
