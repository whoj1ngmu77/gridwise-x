"""Synthetic charging-session dataset for Phase 3 (spec v0.2, section A6).

SYNTHETIC DATA: every row is generated from the documented driver-type model
in app.simulation.departures. No real sessions are involved.

Columns
-------
Features (known when the car ARRIVES, so the model may use them):
    arrival_h        clock hour of arrival, e.g. 8.25 = 08:15
    weekday          0 = Monday ... 6 = Sunday
    declared_stay_h  stay the driver declares, rounded to 15 min
    energy_kwh       battery-side energy requested
Hidden (for analysis only, NEVER a model input):
    driver_type      commuter / shopper / visitor
Target:
    actual_stay_h    how long the car really stays
"""

import numpy as np
import pandas as pd

from app.simulation.departures import DRIVER_TYPES, sample_actual_departure

FEATURES = ["arrival_h", "weekday", "declared_stay_h", "energy_kwh"]
HIDDEN = ["driver_type"]
TARGET = "actual_stay_h"
MAX_STAY_H = 14.0
ENERGY_RANGE_KWH = (5.0, 50.0)


def generate_sessions(n: int, sigma: float, seed: int) -> pd.DataFrame:
    """Generate n synthetic sessions with driver-noise level sigma."""
    if n <= 0:
        raise ValueError(f"n must be positive, got {n}")
    rng = np.random.default_rng(seed)
    probs = [t.probability for t in DRIVER_TYPES]
    rows = []
    for _ in range(n):
        dtype = DRIVER_TYPES[rng.choice(len(DRIVER_TYPES), p=probs)]
        arrival_h = round(rng.uniform(*dtype.arrival_hours) * 4) / 4
        weekday = int(rng.integers(0, 5)) if dtype.name == "commuter" else int(rng.integers(0, 7))
        declared_h = max(0.25, round(rng.uniform(*dtype.declared_stay_h) * 4) / 4)
        energy_kwh = round(float(rng.uniform(*ENERGY_RANGE_KWH)), 1)
        actual_h = sample_actual_departure(
            0.0, declared_h, sigma, dtype.mu, rng, max_end_h=MAX_STAY_H
        )
        rows.append(
            {
                "arrival_h": arrival_h,
                "weekday": weekday,
                "declared_stay_h": declared_h,
                "energy_kwh": energy_kwh,
                "driver_type": dtype.name,
                TARGET: actual_h,
            }
        )
    return pd.DataFrame(rows)


def make_splits(
    n_train: int,
    n_calib: int,
    n_test: int,
    sigma_train: float,
    sigma_test: float,
    seed: int,
) -> dict[str, pd.DataFrame]:
    """Train / calibration / test sets from INDEPENDENT seeds (no shared rows).

    Train and calibration use sigma_train; test may use a different sigma_test,
    which is how RQ2 measures coverage under a change in driver behaviour.
    """
    return {
        "train": generate_sessions(n_train, sigma_train, seed),
        "calib": generate_sessions(n_calib, sigma_train, seed + 1_000_000),
        "test": generate_sessions(n_test, sigma_test, seed + 2_000_000),
    }
