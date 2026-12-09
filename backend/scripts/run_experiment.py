"""Run the Phase 6 experiment and append results to data/experiments/results.csv.

Usage (from backend/):
  python -m scripts.run_experiment [n_scenarios] [solver]
Defaults: 100 scenarios x sigma {0, 0.1, 0.2, 0.3, 0.4} x grid {20 kW}, solver "cbc".
Safe to stop with Ctrl+C and run again: finished scenarios are skipped.
"""

import sys
from pathlib import Path

from app.experiments import run_experiment

OUT = Path(__file__).resolve().parents[2] / "data" / "experiments" / "results.csv"


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    solver = sys.argv[2] if len(sys.argv) > 2 else "cbc"
    sigmas = [0.0, 0.1, 0.2, 0.3, 0.4]
    run_experiment(OUT, grids_kw=[20.0], sigmas=sigmas, seeds=range(n), solver=solver)
    print(f"done -> {OUT}")


if __name__ == "__main__":
    main()
