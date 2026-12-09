"""Plug the LP into the simulation engine as a receding-horizon (MPC) scheduler.

Every step the engine calls the scheduler; it turns each active EV's departure
estimate into step deadlines, solves the LP over the remaining horizon and
returns ONLY the first step. If the LP fails it falls back to EDF and counts it
(spec v0.2, section 8), so a failure is visible in the results, never hidden.

Deadline functions return absolute times in hours (lower, point, upper):
  LP-D  declared_deadlines              trust the driver
  LP-U  interval_deadlines(lo, hi)      conservative = lower bound, nominal = point
  LP-O  oracle_deadlines(actual)        knows the true departure (evaluation only)
"""

from collections.abc import Callable, Mapping, Sequence

from app.electrical.battery import EVSpec, EVState
from app.electrical.constraints import StepLimits
from app.optimization.baselines import earliest_deadline_first
from app.optimization.lp import DEFAULT_WEIGHTS, LPError, LPWeights, solve_lp
from app.simulation.timegrid import deadlines_from_interval, promote_deadlines

DeadlineFn = Callable[[EVSpec], tuple[float, float, float]]


def declared_deadlines(spec: EVSpec) -> tuple[float, float, float]:
    d = spec.declared_departure_h
    return d, d, d


def interval_deadlines(lower_factor: float, upper_factor: float) -> DeadlineFn:
    """Interval [a + lower*stay, a + upper*stay] around the declared stay (point = declared)."""

    def fn(spec: EVSpec) -> tuple[float, float, float]:
        stay = spec.declared_departure_h - spec.arrival_h
        return (
            spec.arrival_h + lower_factor * stay,
            spec.declared_departure_h,
            spec.arrival_h + upper_factor * stay,
        )

    return fn


def oracle_deadlines(actual_h: Mapping[str, float]) -> DeadlineFn:
    def fn(spec: EVSpec) -> tuple[float, float, float]:
        a = actual_h[spec.ev_id]
        return a, a, a

    return fn


class LPScheduler:
    def __init__(
        self,
        deadline_fn: DeadlineFn,
        limits: StepLimits,
        weights: LPWeights = DEFAULT_WEIGHTS,
    ):
        self.deadline_fn = deadline_fn
        self.limits = limits
        self.weights = weights
        self.solver = "auto"  # "auto" | "highs" | "cbc" (pin it for reproducible experiments)
        self.solve_ms: list[float] = []
        self.fallbacks = 0
        self.promotions = 0

    def __call__(
        self, active: Sequence[EVState], capacity_kw: float, dt_h: float, k: int
    ) -> dict[str, float]:
        deadlines = {}
        for s in active:
            d = deadlines_from_interval(*self.deadline_fn(s.spec), dt_h)
            d, log = promote_deadlines(d, k)
            self.promotions += len(log)
            deadlines[s.spec.ev_id] = d
        try:
            result = solve_lp(
                active,
                deadlines,
                k,
                self.limits.grid_max_kw,
                self.limits.solar_available_kw,
                dt_h,
                self.weights,
                self.solver,
            )
        except LPError:
            self.fallbacks += 1
            return earliest_deadline_first(active, capacity_kw, dt_h, k)
        self.solve_ms.append(result.solve_ms)
        return result.allocation_kw
