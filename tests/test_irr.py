"""코더 간 신뢰도 계수 검증.

손계산이 가능한 작은 표본으로 기대값을 고정하고, 계산식이 공유하는 실수를
검증이 되풀이하지 않도록 **정의에서 직접 계산한 값**을 쓴다.
"""
import numpy as np
import pytest

from irr import (
    cohen_kappa,
    gwet_ac1,
    krippendorff_alpha,
    krippendorff_alpha_matrix,
    percent_agreement,
)


def test_percent_agreement_hand_counted(pair):
    a, b = pair
    # 10건 중 8건 일치
    assert percent_agreement(a, b) == pytest.approx(0.8)


def test_cohen_kappa_hand_counted():
    # a=[1,1,0,0], b=[1,0,0,0] → po=.75, pe=.5*.25+.5*.75=.5, κ=.5
    a = np.array([1, 1, 0, 0])
    b = np.array([1, 0, 0, 0])
    assert cohen_kappa(a, b) == pytest.approx(0.5)


def test_gwet_ac1_hand_counted():
    # pi1=(.5+.25)/2=.375, pi0=.625 → pe=(.375·.625+.625·.375)/1=.46875
    # AC1=(.75-.46875)/(1-.46875)=.529411…
    a = np.array([1, 1, 0, 0])
    b = np.array([1, 0, 0, 0])
    assert gwet_ac1(a, b) == pytest.approx((0.75 - 0.46875) / (1 - 0.46875))


def test_kappa_paradox_rare_positive(rare_pair):
    """일치율은 높은데 κ 가 낮아지는 유병률 역설 — AC1 이 이를 완화한다."""
    a, b = rare_pair
    po = percent_agreement(a, b)
    k = cohen_kappa(a, b)
    ac1 = gwet_ac1(a, b)
    assert po == pytest.approx(0.9)
    assert k < po - 0.3          # κ 가 일치율보다 크게 낮다
    assert ac1 > k               # AC1 은 상대적으로 견고하다


def test_perfect_agreement_gives_one():
    a = np.array([1, 0, 1, 1, 0])
    assert cohen_kappa(a, a) == pytest.approx(1.0)
    assert gwet_ac1(a, a) == pytest.approx(1.0)
    assert krippendorff_alpha(a, a) == pytest.approx(1.0)


def test_krippendorff_symmetric_and_bounded(pair):
    a, b = pair
    assert krippendorff_alpha(a, b) == pytest.approx(krippendorff_alpha(b, a))
    assert -1.0 <= krippendorff_alpha(a, b) <= 1.0


def test_degenerate_inputs_return_nan_or_one():
    same = np.array([0, 0, 0, 0])
    # κ: 우연일치 pe=1 이라 정의되지 않는다
    assert np.isnan(cohen_kappa(same, same))
    # AC1: 한 범주만 있으면 우연일치가 0 이므로 완전일치로 계산된다(정의상 1)
    assert gwet_ac1(same, same) == pytest.approx(1.0)
    # Krippendorff: 우연일치 기대값이 0 이라 정의되지 않는다
    assert np.isnan(krippendorff_alpha(same, same))


# ------------------------------------------------------------------
#  다중 코더 일반형
# ------------------------------------------------------------------
def test_matrix_form_matches_two_coder_form(pair):
    a, b = pair
    m = np.column_stack([a, b])
    assert krippendorff_alpha_matrix(m) == pytest.approx(
        krippendorff_alpha(a, b), abs=1e-12
    )


def test_three_coders_perfect_agreement():
    m = np.array([[1, 1, 1], [0, 0, 0], [1, 1, 1], [0, 0, 0]], dtype=float)
    assert krippendorff_alpha_matrix(m) == pytest.approx(1.0)


def test_missing_ratings_are_weighted_not_dropped():
    """부분 중복 코딩에서도 계산되어야 한다 — 단독 판정 단위는 정보가 없어 제외."""
    m = np.array(
        [
            [1, 1, np.nan],
            [0, 0, 0],
            [1, np.nan, 1],
            [0, 0, 1],
        ],
        dtype=float,
    )
    alpha = krippendorff_alpha_matrix(m)
    assert not np.isnan(alpha)
    assert -1.0 <= alpha <= 1.0
    # 단독 판정만 있는 단위는 결과를 바꾸지 않는다
    m2 = np.vstack([m, [1, np.nan, np.nan]])
    assert krippendorff_alpha_matrix(m2) == pytest.approx(alpha)


def test_matrix_form_rejects_no_overlap():
    m = np.array([[1, np.nan], [np.nan, 0]], dtype=float)
    assert np.isnan(krippendorff_alpha_matrix(m))
