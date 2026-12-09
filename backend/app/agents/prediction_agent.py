"""Prediction Agent: departure interval for each car, from arrival-time data only.

It receives the EVSpec (what is known at arrival) and NEVER the simulator's
actual departure, so leakage is impossible by construction.

Without a calibrated conformal model (or with fewer than MIN_CALIB calibration
sessions) it falls back to the declared stay with a wide default interval
[0.5, 1.5] x stay and says so in fallback_used (spec v0.2, section A7).
"""

from collections.abc import Mapping

import pandas as pd

from app.agents.messages import DepartureEstimate
from app.electrical.battery import EVSpec
from app.prediction.conformal import SplitConformal

MIN_CALIB = 30
FALLBACK_FACTORS = (0.5, 1.5)


class PredictionAgent:
    def __init__(
        self,
        conformal: SplitConformal | None,
        clock_arrival_h: float = 9.0,
        weekday: int = 2,
        context: Mapping[str, tuple[float, int]] | None = None,
    ):
        """Calendar context, because EVSpec times are relative to the scenario start:
        context[ev_id] = (clock arrival hour, weekday) per car; otherwise the default
        clock_arrival_h / weekday is used for every car (reference scenario)."""
        self.conformal = conformal
        self.clock_arrival_h = clock_arrival_h
        self.weekday = weekday
        self.context = dict(context or {})
        self._cache: dict[str, DepartureEstimate] = {}

    def estimate(self, spec: EVSpec) -> DepartureEstimate:
        if spec.ev_id not in self._cache:  # one estimate per car, made at arrival
            self._cache[spec.ev_id] = self._estimate(spec)
        return self._cache[spec.ev_id]

    def _estimate(self, spec: EVSpec) -> DepartureEstimate:
        stay_h = spec.declared_departure_h - spec.arrival_h
        cp = self.conformal
        if cp is None or cp.q is None or cp.n_calib < MIN_CALIB:
            lo, hi = FALLBACK_FACTORS
            return DepartureEstimate(
                ev_id=spec.ev_id,
                lower_h=spec.arrival_h + lo * stay_h,
                point_h=spec.declared_departure_h,
                upper_h=spec.arrival_h + hi * stay_h,
                coverage_target=0.0,
                n_calib=0 if cp is None else cp.n_calib,
                fallback_used=True,
            )
        clock_h, weekday = self.context.get(spec.ev_id, (self.clock_arrival_h, self.weekday))
        row = pd.DataFrame(
            [
                {
                    "arrival_h": clock_h,
                    "weekday": weekday,
                    "declared_stay_h": stay_h,
                    "energy_kwh": spec.target_energy_kwh
                    - spec.capacity_kwh * spec.initial_soc_pct / 100,
                }
            ]
        )
        lower, point, upper = (float(x[0]) for x in cp.predict_interval(row))
        return DepartureEstimate(
            ev_id=spec.ev_id,
            lower_h=spec.arrival_h + lower,
            point_h=spec.arrival_h + point,
            upper_h=spec.arrival_h + upper,
            coverage_target=1 - cp.alpha,
            n_calib=cp.n_calib,
            fallback_used=False,
        )
