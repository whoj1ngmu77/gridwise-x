"""Plan C extension (decision D10): can a front-loaded, urgency-aware LP-U beat EDF?

Diagnosis from the main experiment: the LP plans "just in time" and is indifferent
to WHICH car uses the early time steps, so a car that leaves early can miss energy
that EDF (always earliest deadline first, as soon as possible) would have delivered.
Fix tested here: an urgency cost  wU * k / tau_i  per kW, which makes the LP serve
cars with earlier conservative deadlines first, optionally without the fairness term.

Protocol: tune on seeds 0-29 at sigma 0.2 only, freeze the winner in docs/decisions.md
(D10), then evaluate once on fresh seeds 1000-1099 at every sigma. SIMULATED.
"""

from dataclasses import replace

from app.electrical.constraints import StepLimits
from app.experiments import make_lpu
from app.optimization.baselines import BASELINES
from app.optimization.lp import DEFAULT_WEIGHTS
from app.prediction.conformal import SplitConformal
from app.simulation.random_scenarios import Scenario

TUNE_SEEDS = range(0, 30)
TUNE_SIGMA = 0.2
EVAL_SEEDS = range(1000, 1100)

VARIANTS = {"LP-U": DEFAULT_WEIGHTS}
for _u in (0.1, 0.5, 2.0):
    VARIANTS[f"LP-U+u{_u}"] = replace(DEFAULT_WEIGHTS, urgency=_u)
    VARIANTS[f"LP-U+u{_u}-nofair"] = replace(DEFAULT_WEIGHTS, urgency=_u, fairness=0.0)


def _with_solver(sched, solver: str):
    sched.solver = solver
    return sched


def tuning_schedulers(sc: Scenario, limits: StepLimits, cp: SplitConformal, solver: str) -> dict:
    lps = {n: _with_solver(make_lpu(sc, limits, cp, w), solver) for n, w in VARIANTS.items()}
    return {"B3-EDF": BASELINES["B3-EDF"], **lps}


def eval_schedulers(chosen: str):
    """EDF, the original LP-U and the single frozen variant: nothing else is tested."""

    def fn(sc: Scenario, limits: StepLimits, cp: SplitConformal, solver: str) -> dict:
        names = ["LP-U", chosen] if chosen != "LP-U" else ["LP-U"]
        lps = {n: _with_solver(make_lpu(sc, limits, cp, VARIANTS[n]), solver) for n in names}
        return {"B3-EDF": BASELINES["B3-EDF"], **lps}

    return fn
