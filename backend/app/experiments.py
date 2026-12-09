"""Phase 6 experiment: every method on the same random scenarios (paired design).

One row per (grid limit, sigma, scenario seed, method). Results are appended to a
CSV after each scenario, so a long run can be stopped and resumed.
SIMULATED results on synthetic scenarios.
"""

import csv
import statistics
from collections.abc import Callable
from pathlib import Path

from app.agents.coordinator import Coordinator
from app.agents.grid_guardian import GridGuardian
from app.agents.prediction_agent import PredictionAgent
from app.agents.renewable_agent import RenewableAgent
from app.electrical.constraints import StepLimits
from app.optimization.baselines import BASELINES
from app.optimization.lp import DEFAULT_WEIGHTS, LPWeights
from app.optimization.lp_scheduler import LPScheduler, declared_deadlines, oracle_deadlines
from app.prediction.conformal import SplitConformal
from app.prediction.dataset import make_splits
from app.prediction.model import RFDeparturePredictor
from app.simulation.engine import run_simulation
from app.simulation.random_scenarios import Scenario, random_scenario

SOLAR_KW = 15.0
METHODS = ["B1-uncontrolled", "B2-equal-share", "B3-EDF", "LP-D", "LP-P", "LP-U", "LP-O"]
FIELDS = [
    "grid_kw", "sigma", "seed", "method", "solver",
    "ev_met_pct", "unmet_kwh", "peak_grid_kw", "grid_energy_kwh",
    "solar_used_kwh", "solar_utilization_pct", "jain_index",
    "solve_ms_p50", "solve_ms_p95", "fallbacks",
]  # fmt: skip


def train_prediction(seed: int = 2026) -> SplitConformal:
    """RF + log-scale conformal, trained and calibrated at sigma_train = 0.2."""
    s = make_splits(5_000, 2_000, 10, 0.2, 0.2, seed)
    rf = RFDeparturePredictor(seed=seed).fit(s["train"])
    return SplitConformal(rf, 0.1, "log").calibrate(s["calib"])


def make_lpu(
    sc: Scenario, limits: StepLimits, cp: SplitConformal, weights: LPWeights = DEFAULT_WEIGHTS
) -> Coordinator:
    """LP-U: the full agent pipeline (prediction interval -> LP -> Guardian)."""
    return Coordinator(
        PredictionAgent(cp, context=sc.context),
        RenewableAgent(lambda k: limits.solar_available_kw),
        GridGuardian(limits.grid_max_kw),
        weights,
    )


def paired(df, a: str, b: str, metric: str = "unmet_kwh") -> tuple[float, float, float, float]:
    """Mean and 95 % CI of per-scenario (a - b), plus % of scenarios where a is better/worse."""
    wide = df.pivot_table(index="seed", columns="method", values=metric)
    d = wide[a] - wide[b]
    ci = 1.96 * d.std(ddof=1) / len(d) ** 0.5 if len(d) > 1 else 0.0
    return float(d.mean()), float(ci), (d < -1e-6).mean() * 100, (d > 1e-6).mean() * 100


def _schedulers(sc: Scenario, limits: StepLimits, cp: SplitConformal, solver: str) -> dict:
    point_agent = PredictionAgent(cp, context=sc.context)

    def point_only(spec):  # LP-P: trust the point prediction, ignore the interval
        p = point_agent.estimate(spec).point_h
        return p, p, p

    kw = {"limits": limits}
    lp = {
        "LP-D": LPScheduler(declared_deadlines, **kw),
        "LP-P": LPScheduler(point_only, **kw),
        "LP-U": make_lpu(sc, limits, cp),
        "LP-O": LPScheduler(oracle_deadlines(sc.actual_departure_h), **kw),
    }
    for sched in lp.values():
        sched.solver = solver
    return {**BASELINES, **lp}


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def run_experiment(
    out_csv: Path,
    grids_kw: list[float],
    sigmas: list[float],
    seeds: range,
    solver: str = "cbc",
    progress: Callable[[str], None] = print,
    schedulers_fn: Callable[..., dict] = _schedulers,
) -> None:
    done = set()
    if out_csv.exists():
        with out_csv.open() as f:
            done = {
                (float(r["grid_kw"]), float(r["sigma"]), int(r["seed"])) for r in csv.DictReader(f)
            }
    else:
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        with out_csv.open("w", newline="") as f:
            csv.DictWriter(f, FIELDS).writeheader()

    cp = train_prediction()
    total = len(grids_kw) * len(sigmas) * len(seeds)
    count = 0
    for grid_kw in grids_kw:
        limits = StepLimits(grid_max_kw=grid_kw, solar_available_kw=SOLAR_KW)
        for sigma in sigmas:
            for seed in seeds:
                count += 1
                if (grid_kw, sigma, seed) in done:
                    continue
                sc = random_scenario(seed, sigma)
                rows = []
                for name, sched in schedulers_fn(sc, limits, cp, solver).items():
                    r = run_simulation(
                        sc.specs, sched, name, limits, departures_h=sc.actual_departure_h
                    )
                    ms = getattr(sched, "solve_ms", [])
                    rows.append(
                        {
                            "grid_kw": grid_kw, "sigma": sigma, "seed": seed, "method": name,
                            "solver": solver if ms else "",
                            **{k: round(v, 6) for k, v in r.metrics.items()},
                            "solve_ms_p50": round(statistics.median(ms), 3) if ms else 0.0,
                            "solve_ms_p95": round(_percentile(ms, 0.95), 3),
                            "fallbacks": getattr(sched, "fallbacks", 0),
                        }
                    )  # fmt: skip
                with out_csv.open("a", newline="") as f:
                    csv.DictWriter(f, FIELDS).writerows(rows)
                progress(f"[{count}/{total}] grid {grid_kw:.0f} kW, sigma {sigma}, seed {seed}")
