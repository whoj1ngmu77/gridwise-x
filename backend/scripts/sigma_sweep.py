"""Reference scenario under uncertain departures: baselines B1-B3 vs sigma.

Usage (from backend/):  python -m scripts.sigma_sweep [n_seeds]
SIMULATED results on one illustrative scenario with synthetic departures
(mu_g = 0). Mean +/- 95 % CI over seeds; the same seeds are used for every
baseline (paired comparison).
"""

import sys

import numpy as np

from app.electrical.constraints import StepLimits
from app.optimization.baselines import BASELINES
from app.simulation.departures import reference_actual_departures
from app.simulation.engine import run_simulation
from app.simulation.scenarios import reference_ev_specs

LIMITS = StepLimits(grid_max_kw=50.0, solar_available_kw=15.0)
SIGMAS = (0.0, 0.1, 0.2, 0.3, 0.4)


def ci95(values: list[float]) -> tuple[float, float]:
    arr = np.asarray(values)
    half = 1.96 * arr.std(ddof=1) / np.sqrt(len(arr)) if len(arr) > 1 else 0.0
    return float(arr.mean()), float(half)


def main(n_seeds: int = 200) -> None:
    specs = reference_ev_specs()
    print(f"\nReference scenario, {n_seeds} departure draws per sigma (SIMULATED)")
    print(f"{'sigma':<7}{'scheduler':<18}{'unmet kWh':>18}{'EVs met %':>18}")
    for sigma in SIGMAS:
        for name, scheduler in BASELINES.items():
            unmet, met = [], []
            for seed in range(n_seeds):
                deps = reference_actual_departures(specs, sigma, seed)
                r = run_simulation(specs, scheduler, name, LIMITS, departures_h=deps)
                unmet.append(r.metrics["unmet_kwh"])
                met.append(r.metrics["ev_met_pct"])
            (u, uh), (m, mh) = ci95(unmet), ci95(met)
            print(f"{sigma:<7}{name:<18}{u:>10.2f} ± {uh:<5.2f}{m:>10.1f} ± {mh:<5.1f}")
        print()


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
