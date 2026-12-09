"""Plan C, step 1: tune the urgency variants on seeds 0-29 at sigma 0.2 ONLY.

Usage (from backend/):  python -m scripts.tune_lp [solver]
Writes data/experiments/tuning.csv (resumable) and ranks the variants.
"""

import sys
from pathlib import Path

import pandas as pd

from app.experiments import paired, run_experiment
from app.extension import TUNE_SEEDS, TUNE_SIGMA, VARIANTS, tuning_schedulers

OUT = Path(__file__).resolve().parents[2] / "data" / "experiments" / "tuning.csv"


def main() -> None:
    solver = sys.argv[1] if len(sys.argv) > 1 else "cbc"
    run_experiment(
        OUT, [20.0], [TUNE_SIGMA], TUNE_SEEDS, solver, schedulers_fn=tuning_schedulers
    )
    df = pd.read_csv(OUT)
    rows = []
    for name in VARIANTS:
        g = df[df["method"] == name]
        rows.append((g["unmet_kwh"].mean(), -g["ev_met_pct"].mean(), name))
    print(f"\nTUNING · sigma {TUNE_SIGMA} · seeds 0-29 (SIMULATED) · ranked by unmet energy")
    print(f"{'variant':<20}{'unmet':>7}{'EVs met %':>11}{'vs LP-U (paired)':>20}{'vs EDF':>16}")
    for unmet, neg_met, name in sorted(rows):
        du, cu, _, _ = paired(df, name, "LP-U")
        de, ce, _, _ = paired(df, name, "B3-EDF")
        print(
            f"{name:<20}{unmet:>7.2f}{-neg_met:>11.1f}"
            f"{du:>+12.2f} ± {cu:<5.2f}{de:>+9.2f} ± {ce:.2f}"
        )
    best = sorted(rows)[0][2]
    print(f"\nchosen (lowest unmet energy, ties -> more EVs met): {best}")
    print("freeze it before testing:")
    print(f"  python -m scripts.eval_extension {best}")


if __name__ == "__main__":
    main()
