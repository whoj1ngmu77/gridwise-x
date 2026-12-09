"""Synthetic dataset tests: schema, reproducibility, documented properties, no leakage."""

import math

import numpy as np
import pytest

from app.prediction.dataset import (
    FEATURES,
    HIDDEN,
    MAX_STAY_H,
    TARGET,
    generate_sessions,
    make_splits,
)
from app.simulation.departures import DRIVER_TYPES

TYPES = {t.name: t for t in DRIVER_TYPES}


def test_schema_and_size():
    df = generate_sessions(200, sigma=0.2, seed=1)
    assert len(df) == 200
    assert list(df.columns) == FEATURES + HIDDEN + [TARGET]


def test_features_never_contain_hidden_or_target():
    assert TARGET not in FEATURES
    assert not set(HIDDEN) & set(FEATURES)


def test_same_seed_reproduces_and_different_seed_differs():
    a = generate_sessions(100, 0.2, seed=5)
    b = generate_sessions(100, 0.2, seed=5)
    c = generate_sessions(100, 0.2, seed=6)
    assert a.equals(b)
    assert not a.equals(c)


def test_driver_type_shares_match_spec():
    df = generate_sessions(20_000, 0.2, seed=2)
    shares = df["driver_type"].value_counts(normalize=True)
    for t in DRIVER_TYPES:
        assert shares[t.name] == pytest.approx(t.probability, abs=0.02)


def test_value_ranges_follow_driver_types():
    df = generate_sessions(3_000, 0.2, seed=3)
    for name, group in df.groupby("driver_type"):
        t = TYPES[name]
        assert group["arrival_h"].between(*t.arrival_hours).all()
        low, high = max(0.25, t.declared_stay_h[0]), t.declared_stay_h[1]
        assert group["declared_stay_h"].between(low, high).all()
    assert (df.loc[df["driver_type"] == "commuter", "weekday"] < 5).all()
    assert ((df["declared_stay_h"] * 4) % 1 == 0).all()  # 15-minute declarations
    assert df[TARGET].between(5 / 60, MAX_STAY_H).all()


def test_zero_noise_gives_exact_type_bias():
    df = generate_sessions(500, sigma=0.0, seed=4)
    expected = df["declared_stay_h"] * df["driver_type"].map(lambda n: math.exp(TYPES[n].mu))
    assert np.allclose(df[TARGET], expected)


def test_splits_are_independent_and_test_sigma_differs():
    s = make_splits(300, 300, 300, sigma_train=0.2, sigma_test=0.4, seed=10)
    assert not s["train"].equals(s["calib"])
    assert not s["calib"].equals(s["test"])
    log_ratio = np.log(s["test"][TARGET] / s["test"]["declared_stay_h"])
    log_ratio_train = np.log(s["train"][TARGET] / s["train"]["declared_stay_h"])
    assert log_ratio.std() > log_ratio_train.std()  # noisier test drivers


def test_rejects_non_positive_n():
    with pytest.raises(ValueError):
        generate_sessions(0, 0.2, seed=1)
