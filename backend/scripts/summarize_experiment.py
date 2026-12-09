"""Summarize data/experiments/results.csv: RQ3 (unmet energy) and RQ4 (solve time).

Usage (from backend/):  python -m scripts.summarize_experiment
Means with 95 % CIs; differences vs EDF are PAIRED (same scenarios), so their CI
is computed on per-scenario differences.
"""

from pathlib import Path

import numpy as np
import pandas as pd

CSV = Path(__file__).resolve().parents[2] / "data" / "experiments" / "results.csv"
ORDER = ["B1-uncontrolled", "B2-equal-share", "B3-EDF", "LP-D", "LP-P", "LP-U", "LP-O"]


def ci95(x: pd.Series) -> float:
    return float(1.96 * x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 1 else 0.0


def main() -> None:
    df = pd.read_csv(CSV)
    for (grid, sigma), g in df.groupby(["grid_kw", "sigma"]):
        n = g["seed"].nunique()
        print(f"\ngrid {grid:.0f} kW + 15 kW solar · sigma {sigma} · {n} scenarios (SIMULATED)")
        print(f"{'method':<17}{'unmet kWh':>16}{'vs EDF (paired)':>20}{'EVs met %':>11}{'Jain':>7}")
        edf = g[g["method"] == "B3-EDF"].set_index("seed")["unmet_kwh"]
        for m in ORDER:
            gm = g[g["method"] == m]
            if gm.empty:
                continue
            diff = gm.set_index("seed")["unmet_kwh"] - edf
            print(
                f"{m:<17}{gm['unmet_kwh'].mean():>9.2f} ± {ci95(gm['unmet_kwh']):<5.2f}"
                f"{diff.mean():>+12.2f} ± {ci95(diff):<5.2f}"
                f"{gm['ev_met_pct'].mean():>11.1f}{gm['jain_index'].mean():>7.3f}"
            )
    lp = df[df["solve_ms_p50"] > 0]
    print("\nRQ4 · LP solve time per 5-min step (ms), median of per-run p50 / p95:")
    for m, g in lp.groupby("method"):
        solvers = ", ".join(sorted(g["solver"].dropna().unique()))
        p50, p95 = g["solve_ms_p50"].median(), g["solve_ms_p95"].median()
        fallbacks = int(g["fallbacks"].sum())
        print(
            f"  {m:<6} p50 {p50:7.1f}   p95 {p95:7.1f}   solver {solvers}   fallbacks {fallbacks}"
        )


if __name__ == "__main__":
    main()
