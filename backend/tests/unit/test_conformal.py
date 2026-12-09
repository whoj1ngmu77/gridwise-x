"""Conformal tests: the quantile rule by hand, interval shape, and empirical coverage."""

import math

import numpy as np
import pytest

from app.prediction.conformal import (
    MIN_STAY_H,
    SplitConformal,
    conformal_quantile,
    mpiw,
    picp,
)
from app.prediction.dataset import TARGET, generate_sessions, make_splits
from app.prediction.model import DeclaredBaseline, RFDeparturePredictor


@pytest.mark.parametrize(
    ("n", "expected"),
    [(9, 9.0), (19, 18.0), (99, 90.0)],  # k = ceil((n+1)*0.9): 9, 18, 90
)
def test_quantile_index_by_hand(n, expected):
    scores = np.arange(1, n + 1, dtype=float)[::-1]  # unsorted on purpose
    assert conformal_quantile(scores, alpha=0.1) == expected


def test_too_few_calibration_points_gives_infinite_interval():
    assert conformal_quantile(np.array([1.0, 2.0, 3.0, 4.0, 5.0]), alpha=0.1) == math.inf


@pytest.mark.parametrize("alpha", [0.0, 1.0, -0.1])
def test_invalid_alpha_rejected(alpha):
    with pytest.raises(ValueError):
        conformal_quantile(np.ones(10), alpha)


def test_picp_and_mpiw_by_hand():
    y = np.array([1.0, 2.0, 3.0, 4.0])
    lo, hi = np.array([0.5, 2.5, 2.0, 4.0]), np.array([1.5, 3.0, 4.0, 5.0])
    assert picp(y, lo, hi) == 0.75  # 2.0 is outside [2.5, 3.0]
    assert mpiw(lo, hi) == pytest.approx((1.0 + 0.5 + 2.0 + 1.0) / 4)


def test_predict_before_calibrate_raises():
    with pytest.raises(RuntimeError):
        SplitConformal(DeclaredBaseline()).predict_interval(generate_sessions(5, 0.2, seed=1))


def test_log_interval_width_scales_with_the_stay():
    calib, test = generate_sessions(500, 0.2, seed=2), generate_sessions(200, 0.2, seed=3)
    cp = SplitConformal(DeclaredBaseline(), 0.1, "log").calibrate(calib)
    lo, point, hi = cp.predict_interval(test)
    long_stay = point > 2
    ratio = hi[long_stay] / point[long_stay]
    assert np.allclose(ratio, math.exp(cp.q))  # same RELATIVE width for every car
    assert np.all((lo <= point) & (point <= hi))
    assert np.all(lo >= MIN_STAY_H)


def test_abs_interval_has_constant_width():
    calib, test = generate_sessions(500, 0.2, seed=4), generate_sessions(200, 0.2, seed=5)
    cp = SplitConformal(DeclaredBaseline(), 0.1, "abs").calibrate(calib)
    _, point, hi = cp.predict_interval(test)
    assert np.allclose(hi - point, cp.q)


@pytest.mark.parametrize("scale", ["log", "abs"])
def test_empirical_coverage_near_target_on_exchangeable_data(scale):
    s = make_splits(3_000, 2_000, 4_000, 0.2, 0.2, seed=11)
    rf = RFDeparturePredictor(n_estimators=100, seed=0).fit(s["train"])
    lo, _, hi = SplitConformal(rf, 0.1, scale).calibrate(s["calib"]).predict_interval(s["test"])
    assert 0.87 <= picp(s["test"][TARGET], lo, hi) <= 0.93


def test_coverage_drops_when_test_drivers_are_noisier():
    s = make_splits(3_000, 2_000, 4_000, 0.2, 0.4, seed=12)
    rf = RFDeparturePredictor(n_estimators=100, seed=0).fit(s["train"])
    lo, _, hi = SplitConformal(rf, 0.1, "log").calibrate(s["calib"]).predict_interval(s["test"])
    assert picp(s["test"][TARGET], lo, hi) < 0.8  # guarantee needs exchangeability
