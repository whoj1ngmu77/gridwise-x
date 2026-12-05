"""Departure generator tests: exact cases plus large-sample statistical checks."""

import math

import numpy as np
import pytest

from app.simulation.departures import (
    DRIVER_TYPES,
    MAX_END_H,
    reference_actual_departures,
    sample_actual_departure,
)
from app.simulation.scenarios import reference_ev_specs
from app.simulation.timegrid import DT_H

SPECS = reference_ev_specs()


def test_zero_noise_zero_bias_returns_declared_exactly():
    deps = reference_actual_departures(SPECS, sigma=0.0, seed=1)
    assert deps == {s.ev_id: s.declared_departure_h for s in SPECS}


def test_zero_noise_bias_is_deterministic_scaling():
    rng = np.random.default_rng(0)
    d = sample_actual_departure(0.0, 2.0, sigma=0.0, mu=-0.10, rng=rng)
    assert d == pytest.approx(2.0 * math.exp(-0.10))  # shopper leaves ~9.5 % early


def test_same_seed_reproduces_and_different_seed_differs():
    a = reference_actual_departures(SPECS, sigma=0.25, seed=42)
    b = reference_actual_departures(SPECS, sigma=0.25, seed=42)
    c = reference_actual_departures(SPECS, sigma=0.25, seed=43)
    assert a == b
    assert a != c


def test_declared_stay_is_the_median_and_mean_is_higher():
    """Large-sample check of the documented log-normal properties (fixed seed)."""
    rng = np.random.default_rng(2026)
    sigma = 0.25
    ratios = np.array(
        [sample_actual_departure(0.0, 2.0, sigma, 0.0, rng) / 2.0 for _ in range(20_000)]
    )
    assert np.median(ratios) == pytest.approx(1.0, abs=0.01)
    assert ratios.mean() == pytest.approx(math.exp(sigma**2 / 2), abs=0.01)  # ~1.032
    assert np.log(ratios).std() == pytest.approx(sigma, abs=0.01)


def test_departures_are_clipped_to_valid_range():
    rng = np.random.default_rng(7)
    for _ in range(2_000):
        d = sample_actual_departure(1.0, 3.0, sigma=3.0, mu=0.0, rng=rng)  # absurd noise
        assert 1.0 + DT_H - 1e-12 <= d <= MAX_END_H + 1e-12


def test_negative_sigma_rejected():
    with pytest.raises(ValueError):
        sample_actual_departure(0.0, 1.0, sigma=-0.1, mu=0.0, rng=np.random.default_rng())


def test_driver_type_probabilities_sum_to_one():
    assert sum(t.probability for t in DRIVER_TYPES) == pytest.approx(1.0)
