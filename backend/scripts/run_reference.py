"""Run the reference scenario under baselines B1-B3 and print a comparison.

Usage (from backend/):  python -m scripts.run_reference
Departures = declared (sigma = 0). Illustrative scenario, not experimental results.
"""

from app.electrical.constraints import StepLimits
from app.optimization.baselines import BASELINES
from app.simulation.engine import run_simulation
from app.simulation.scenarios import reference_ev_specs

LIMITS = StepLimits(grid_max_kw=50.0, solar_available_kw=15.0)


def main() -> None:
    specs = reference_ev_specs()
    results = [run_simulation(specs, fn, name, LIMITS) for name, fn in BASELINES.items()]

    print("\nPer-EV final SoC % (target) | unmet kWh")
    header = f"{'EV':<6}{'target':>8}" + "".join(f"{r.scheduler_name:>22}" for r in results)
    print(header)
    for spec in specs:
        row = f"{spec.ev_id:<6}{spec.target_soc_pct:>7.0f}%"
        for r in results:
            o = r.outcomes[spec.ev_id]
            row += f"{o.final_soc_pct:>13.1f}% | {o.unmet_kwh:>5.2f}"
        print(row)

    print("\nFacility metrics")
    for key in results[0].metrics:
        print(f"{key:<24}" + "".join(f"{r.metrics[key]:>22.3f}" for r in results))


if __name__ == "__main__":
    main()
