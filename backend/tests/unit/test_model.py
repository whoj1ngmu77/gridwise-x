"""Predictor tests: metrics by hand, baseline, leakage guard, learning a known bias."""

import math

import numpy as np
import pytest

from app.prediction.dataset import FEATURES, TARGET, generate_sessions
from app.prediction.model import DeclaredBaseline, RFDeparturePredictor, mae, rmse


def test_metrics_by_hand():
    y, p = np.array([1.0, 2.0, 4.0]), np.array([2.0, 2.0, 1.0])
    assert mae(y, p) == pytest.approx(4 / 3)  # (1 + 0 + 3) / 3
    assert rmse(y, p) == pytest.approx(math.sqrt(10 / 3))  # sqrt((1 + 0 + 9) / 3)


def test_baseline_returns_declared_stay():
    df = generate_sessions(50, 0.2, seed=1)
    assert np.array_equal(DeclaredBaseline().fit(df).predict(df), df["declared_stay_h"].to_numpy())


def test_predict_before_fit_raises():
    with pytest.raises(RuntimeError):
        RFDeparturePredictor().predict(generate_sessions(10, 0.2, seed=1))


def test_forest_sees_only_arrival_time_features():
    rf = RFDeparturePredictor(n_estimators=20).fit(generate_sessions(300, 0.2, seed=2))
    assert list(rf.model.feature_names_in_) == FEATURES


def test_forest_learns_type_bias_when_there_is_no_noise():
    """sigma = 0: actual = declared * exp(mu_type). Shopper and visitor feature ranges
    overlap, so the type is not always identifiable; the forest still halves the error."""
    train = generate_sessions(3_000, 0.0, seed=3)
    test = generate_sessions(1_000, 0.0, seed=4)
    rf = RFDeparturePredictor(n_estimators=100, min_samples_leaf=5, seed=0).fit(train)
    rf_mae = mae(test[TARGET], rf.predict(test))
    base_mae = mae(test[TARGET], DeclaredBaseline().predict(test))
    assert rf_mae < 0.5 * base_mae


def test_same_seed_gives_same_predictions():
    train, test = generate_sessions(500, 0.2, seed=5), generate_sessions(100, 0.2, seed=6)
    a = RFDeparturePredictor(n_estimators=30, seed=1).fit(train).predict(test)
    b = RFDeparturePredictor(n_estimators=30, seed=1).fit(train).predict(test)
    assert np.allclose(a, b, rtol=0, atol=1e-12)  # parallel trees: float-order noise only


def test_uninformative_energy_feature_has_no_permutation_importance():
    rf = RFDeparturePredictor(seed=0).fit(generate_sessions(3_000, 0.0, seed=7))
    imp = rf.feature_importances(generate_sessions(1_000, 0.0, seed=8))
    assert abs(imp["energy_kwh"]) < 0.05 * max(imp.values())
