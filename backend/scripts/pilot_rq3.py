"""RQ3 pilot: EDF vs LP-D vs LP-U (agents) vs LP-O on random scenarios.

Usage (from backend/):  python -m scripts.pilot_rq3 [grid_kw] [n_scenarios]
SIMULATED, synthetic scenarios; 15 kW solar. A PILOT: small n, for direction only.
"""

import sys
import time

import numpy as np

from app.agents.coordinator import Coordinator
from app.agents.grid_guardian import GridGuardian
from app.agents.prediction_agent import PredictionAgent
from app.agents.renewable_agent import RenewableAgent
from app.electrical.constraints import StepLimits
from app.optimization.baselines import earliest_deadline_first
from app.optimization.lp_scheduler import LPScheduler, declared_deadlines, oracle_deadlines
from app.prediction.conformal import SplitConformal
from app.prediction.dataset import make_splits
from app.prediction.model import RFDeparturePredictor
from app.simulation.engine import run_simulation
from app.simulation.random_scenarios import random_scenario

SOLAR_KW = 15.0


def main(grid_kw: float = 20.0, n: int = 30) -> None:
    limits = StepLimits(grid_max_kw=grid_kw, solar_available_kw=SOLAR_KW)
    s = make_splits(5_000, 2_000, 10, 0.2, 0.2, 2026)
    rf = RFDeparturePredictor(seed=2026).fit(s["train"])
    cp = SplitConformal(rf, 0.1, "log").calibrate(s["calib"])

    print(f"\nRQ3 pilot · grid {grid_kw:.0f} kW + solar {SOLAR_KW:.0f} kW · {n} scenarios")
    print(f"{'sigma':<7}{'method':<8}{'unmet kWh':>11}{'EVs met %':>11}")
    for sigma in (0.2, 0.4):
        results: dict[str, list[dict]] = {}
        start = time.time()
        for seed in range(n):
            sc = random_scenario(seed, sigma)
            deps = sc.actual_departure_h
            methods = {
                "EDF": earliest_deadline_first,
                "LP-D": LPScheduler(declared_deadlines, limits),
                "LP-U": Coordinator(
                    PredictionAgent(cp, context=sc.context),
                    RenewableAgent(lambda k: SOLAR_KW),
                    GridGuardian(grid_kw),
                ),
                "LP-O": LPScheduler(oracle_deadlines(deps), limits),
            }
            for name, sched in methods.items():
                r = run_simulation(sc.specs, sched, name, limits, departures_h=deps)
                results.setdefault(name, []).append(r.metrics)
        for name, ms in results.items():
            unmet = np.mean([m["unmet_kwh"] for m in ms])
            met = np.mean([m["ev_met_pct"] for m in ms])
            print(f"{sigma:<7}{name:<8}{unmet:>11.2f}{met:>11.1f}")
        print(f"({time.time() - start:.0f} s)")


if __name__ == "__main__":
    a = sys.argv[1:]
    main(float(a[0]) if a else 20.0, int(a[1]) if len(a) > 1 else 30)
