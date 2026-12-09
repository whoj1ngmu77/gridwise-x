"""Plan C, step 2: evaluate ONE frozen variant on fresh seeds 1000-1099 at every sigma.

Usage (from backend/):  python -m scripts.eval_extension <variant> [solver]
Refuses to run unless docs/decisions.md already records the variant as D10, so the
choice is provably fixed before the test data are seen. Writes extension.csv.
"""

import sys
from pathlib import Path

import pandas as pd

from app.experiments import paired, run_experiment
from app.extension import EVAL_SEEDS, VARIANTS, eval_schedulers

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "experiments" / "extension.csv"
SIGMAS = [0.0, 0.1, 0.2, 0.3, 0.4]


def main() -> None:
    chosen = sys.argv[1]
    solver = sys.argv[2] if len(sys.argv) > 2 else "cbc"
    if chosen not in VARIANTS:
        sys.exit(f"unknown variant {chosen!r}; choose from {list(VARIANTS)}")
    d10 = [ln for ln in (ROOT / "docs" / "decisions.md").read_text().splitlines() if "| D10" in ln]
    if not d10 or f"`{chosen}`" not in d10[0]:
        sys.exit(f"record `{chosen}` as D10 in docs/decisions.md first (freeze before testing)")

    run_experiment(OUT, [20.0], SIGMAS, EVAL_SEEDS, solver, schedulers_fn=eval_schedulers(chosen))
    df = pd.read_csv(OUT)
    pairs = [(chosen, "LP-U"), (chosen, "B3-EDF"), ("LP-U", "B3-EDF")]
    for sigma, g in df.groupby("sigma"):
        print(f"\nEXTENSION · sigma {sigma} · seeds 1000-1099, never used for tuning (SIMULATED)")
        for m in ["B3-EDF", "LP-U", chosen]:
            gm = g[g["method"] == m]
            print(f"  {m:<20} unmet {gm['unmet_kwh'].mean():6.2f} kWh   "
                  f"EVs met {gm['ev_met_pct'].mean():5.1f} %")
        for a, b in pairs:
            mean, ci, better, worse = paired(g, a, b)
            star = "*" if abs(mean) > ci else " "
            print(f"  {a:>18} − {b:<7}{mean:+6.2f} ± {ci:4.2f} {star} "
                  f"better {better:3.0f}%  worse {worse:3.0f}%")
    print("\n* = 95 % CI excludes 0")


if __name__ == "__main__":
    main()
