"""Run the reference scenario through the five agents and print the agent log.

Usage (from backend/):  python -m scripts.run_agents [sigma] [seed]
SIMULATED. Prediction: declared stay + log-conformal interval calibrated on
synthetic sessions at sigma 0.2.
"""

import sys

from app.agents.coordinator import Coordinator
from app.agents.grid_guardian import GridGuardian
from app.agents.prediction_agent import PredictionAgent
from app.agents.renewable_agent import RenewableAgent
from app.electrical.constraints import StepLimits
from app.prediction.conformal import SplitConformal
from app.prediction.dataset import generate_sessions
from app.prediction.model import DeclaredBaseline
from app.simulation.departures import reference_actual_departures
from app.simulation.engine import run_simulation
from app.simulation.scenarios import reference_ev_specs

LIMITS = StepLimits(grid_max_kw=50.0, solar_available_kw=15.0)


def main(sigma: float = 0.0, seed: int = 0) -> None:
    specs = reference_ev_specs()
    cp = SplitConformal(DeclaredBaseline(), 0.1, "log").calibrate(
        generate_sessions(2_000, 0.2, 2026)
    )
    coord = Coordinator(PredictionAgent(cp), RenewableAgent(lambda k: 15.0), GridGuardian(50.0))
    deps = reference_actual_departures(specs, sigma, seed)
    result = run_simulation(specs, coord, "agents", LIMITS, departures_h=deps)

    print("\nDeparture estimates (made at arrival)")
    for s in specs:
        e = coord.prediction.estimate(s)
        print(
            f"  {s.ev_id}: [{60 * e.lower_h:.0f}, {60 * e.point_h:.0f}, {60 * e.upper_h:.0f}] min"
        )
    print("\nAgent log, first 4 steps")
    for entry in coord.log:
        if entry.k < 4:
            print(f"  k={entry.k:<3}{entry.agent:<14}{entry.level:<9}{entry.text}")
    print("\nResult:", {k: round(v, 2) for k, v in result.metrics.items()})
    median_ms = sorted(coord.solve_ms)[len(coord.solve_ms) // 2]
    print(f"Fallbacks: {coord.fallbacks}, median LP solve: {median_ms:.0f} ms")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(float(args[0]) if args else 0.0, int(args[1]) if len(args) > 1 else 0)
