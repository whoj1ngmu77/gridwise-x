"""Synthetic driver-departure generator (spec v0.2, section A6).

SYNTHETIC: documented modelling assumptions, not measured behaviour.

    ln(stay_actual / stay_declared) = eps,   eps ~ N(mu_g, sigma^2)
    d_actual = a + clip(stay_declared * exp(eps), dt, max_end_h - a)

* sigma = 0 and mu_g = 0  ->  d_actual = d_declared exactly.
* sigma = 0, mu_g != 0    ->  deterministic bias: stay scaled by exp(mu_g).
* With mu_g = 0 the declared stay is the MEDIAN of the actual stay; the mean
  is larger by exp(sigma^2 / 2) (about +3 % at sigma = 0.25).

The actual departure is simulator-only: agents must never receive it.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from app.electrical.battery import EVSpec
from app.simulation.timegrid import DT_H

MAX_END_H = 12.0  # spec: simulation cap


@dataclass(frozen=True)
class DriverType:
    name: str
    probability: float
    mu: float  # log-bias of actual vs declared stay
    arrival_hours: tuple[float, float]  # clock-hour range (used in Phase 3 datasets)
    declared_stay_h: tuple[float, float]


# Spec A6 table. Biases are assumptions, to be replaced if real data is used.
DRIVER_TYPES: tuple[DriverType, ...] = (
    DriverType("commuter", 0.5, 0.0, (7, 10), (6, 9)),
    DriverType("shopper", 0.3, -0.10, (10, 20), (0.5, 2)),
    DriverType("visitor", 0.2, 0.10, (8, 22), (1, 4)),
)


def sample_actual_departure(
    arrival_h: float,
    declared_departure_h: float,
    sigma: float,
    mu: float,
    rng: np.random.Generator,
    dt_h: float = DT_H,
    max_end_h: float = MAX_END_H,
) -> float:
    """Draw one hidden actual departure time (h)."""
    if sigma < 0:
        raise ValueError(f"sigma must be >= 0, got {sigma}")
    declared_stay_h = declared_departure_h - arrival_h
    eps = mu if sigma == 0 else rng.normal(mu, sigma)
    stay_h = declared_stay_h * math.exp(eps)
    stay_h = min(max(stay_h, dt_h), max_end_h - arrival_h)
    return arrival_h + stay_h


def reference_actual_departures(
    specs: Sequence[EVSpec], sigma: float, seed: int
) -> dict[str, float]:
    """Actual departures for the reference scenario (spec A6: mu_g = 0 for all EVs)."""
    rng = np.random.default_rng(seed)
    return {
        s.ev_id: sample_actual_departure(s.arrival_h, s.declared_departure_h, sigma, 0.0, rng)
        for s in specs
    }
