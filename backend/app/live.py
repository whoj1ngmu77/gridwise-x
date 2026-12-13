"""Live demo service (Phase 8): run ONE real simulation and package it for the UI.

Every number comes from the engine, the predictor and the agents during this run;
nothing is scripted. The UI replays the recorded steps ("replay" mode), so the
same request always gives the same run. SIMULATED data.
"""

from collections import defaultdict
from dataclasses import asdict
from functools import lru_cache

from app.agents.coordinator import Coordinator
from app.electrical.constraints import StepLimits
from app.experiments import SOLAR_KW, make_lpu, train_prediction
from app.extension import VARIANTS
from app.optimization.baselines import BASELINES
from app.optimization.lp_scheduler import LPScheduler, declared_deadlines
from app.simulation.engine import run_simulation
from app.simulation.random_scenarios import random_scenario
from app.simulation.timegrid import DT_H

DEFAULT_METHOD = "LP-U+u2.0"  # D11: best LP from the held-out evaluation (D10)
METHODS = [DEFAULT_METHOD, "LP-U", "LP-D", "B3-EDF", "B2-equal-share", "B1-uncontrolled"]


@lru_cache(maxsize=1)
def prediction_model():
    """Trained once per server process (a few seconds), then reused."""
    return train_prediction()


def _scheduler(method: str, sc, limits: StepLimits):
    if method in BASELINES:
        return BASELINES[method]
    if method == "LP-D":
        return LPScheduler(declared_deadlines, limits=limits)
    return make_lpu(sc, limits, prediction_model(), VARIANTS[method])


def _r(x: float) -> float:
    return round(float(x), 4)


@lru_cache(maxsize=32)
def build_run(method: str, sigma: float, seed: int, grid_kw: float = 20.0) -> dict:
    """Run the scenario once and return everything the UI needs. Treat as read-only."""
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}; choose from {METHODS}")
    sc = random_scenario(seed, sigma)
    limits = StepLimits(grid_max_kw=grid_kw, solar_available_kw=SOLAR_KW)
    sched = _scheduler(method, sc, limits)
    result = run_simulation(sc.specs, sched, method, limits, departures_h=sc.actual_departure_h)

    log_by_k: dict[int, list[dict]] = defaultdict(list)
    for entry in getattr(sched, "log", []):
        log_by_k[entry.k].append(entry.model_dump())
    prediction = None
    if isinstance(sched, Coordinator):
        prediction = {s.ev_id: sched.prediction.estimate(s).model_dump() for s in sc.specs}

    frames = [
        {
            "k": st.k,
            "t_h": _r(st.k * DT_H),
            "grid_kw": _r(st.supply.grid_kw),
            "solar_kw": _r(st.supply.solar_kw),
            "curtailed_kw": _r(st.supply.curtailed_kw),
            "cars": {
                ev: {
                    "soc_pct": _r(st.soc_pct[ev]),
                    "power_kw": _r(st.allocation_kw.get(ev, 0.0)),
                    "present": st.present[ev],
                }
                for ev in st.soc_pct
            },
            "log": log_by_k.get(st.k, []),
        }
        for st in result.steps
    ]
    return {
        "meta": {
            "method": method,
            "sigma": sigma,
            "seed": seed,
            "grid_kw": grid_kw,
            "solar_kw": SOLAR_KW,
            "dt_h": DT_H,
            "n_steps": len(frames),
            "solver": getattr(sched, "solver", None),
            "fallbacks": getattr(sched, "fallbacks", 0),
            "mode": "replay",
            "data": "SIMULATED",
            "agent_log": isinstance(sched, Coordinator),
        },
        "evs": [s.model_dump(mode="json") for s in sc.specs],
        "prediction": prediction,  # what the scheduler used (LP-U methods only)
        "actual_departure_h": sc.actual_departure_h,  # hidden from every scheduler
        "frames": frames,
        "outcomes": {ev: asdict(o) for ev, o in result.outcomes.items()},
        "metrics": {k: _r(v) for k, v in result.metrics.items()},
    }
