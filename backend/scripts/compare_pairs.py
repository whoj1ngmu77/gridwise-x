"""Paired method-vs-method differences in unmet energy (same scenarios), with 95 % CIs.

Usage (from backend/):  python -m scripts.compare_pairs
Negative = first method leaves LESS energy unmet. SIMULATED results.
"""

from pathlib import Path

import numpy as np
import pandas as pd

CSV = Path(__file__).resolve().parents[2] / "data" / "experiments" / "results.csv"
PAIRS = [("LP-U", "LP-D"), ("LP-U", "LP-P"), ("LP-P", "LP-D"), ("LP-O", "LP-U"), ("LP-U", "B3-EDF")]


def main() -> None:
    df = pd.read_csv(CSV)
    wide = df.pivot_table(index=["grid_kw", "sigma", "seed"], columns="method", values="unmet_kwh")
    for (grid, sigma), g in wide.groupby(level=["grid_kw", "sigma"]):
        print(f"\ngrid {grid:.0f} kW · sigma {sigma} · {len(g)} paired scenarios")
        for a, b in PAIRS:
            d = g[a] - g[b]
            ci = 1.96 * d.std(ddof=1) / np.sqrt(len(d))
            better, worse = (d < -1e-6).mean() * 100, (d > 1e-6).mean() * 100
            sig = "*" if abs(d.mean()) > ci else " "
            print(
                f"  {a:>6} − {b:<7}{d.mean():+7.2f} ± {ci:4.2f} kWh {sig}"
                f"  better in {better:3.0f}%  worse in {worse:3.0f}%"
            )
    print("\n* = 95 % CI excludes 0")


if __name__ == "__main__":
    main()
