"""Discrete-time simulation engine, Phase 2 version (spec v0.2, section 7).

Scope for now: constant grid/solar limits, known departures (no prediction
yet), one scheduler deciding each step. The engine is the source of truth:
it owns the clock, applies power, and validates every step with E1-E4.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.electrical.battery import ENERGY_TOL_KWH, EVSpec, EVState
from app.electrical.constraints import (
    StepLimits,
    SupplyDispatch,
    Violation,
    check_step,
    dispatch_supply,
)
from app.optimization.baselines import Scheduler
from app.simulation.metrics import jain_index
from app.simulation.timegrid import DT_H, floor_step, present_steps


class SimulationError(RuntimeError):
    """A schedule violated the electrical constraints."""

    def __init__(self, k: int, violations: list[Violation]):
        self.k = k
        self.violations = violations
        details = "; ".join(v.message for v in violations)
        super().__init__(f"step {k}: {details}")


@dataclass(frozen=True)
class StepRecord:
    k: int
    allocation_kw: dict[str, float]
    supply: SupplyDispatch
    soc_pct: dict[str, float] = field(default_factory=dict)  # every car, after this step
    present: dict[str, bool] = field(default_factory=dict)  # parked during this step


@dataclass(frozen=True)
class EVOutcome:
    ev_id: str
    requested_kwh: float  # battery-side need at arrival
    delivered_kwh: float  # battery-side energy actually stored
    unmet_kwh: float  # battery-side shortfall when the car left
    final_soc_pct: float
    met_target: bool


@dataclass
class SimulationResult:
    scheduler_name: str
    steps: list[StepRecord] = field(default_factory=list)
    outcomes: dict[str, EVOutcome] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)


def run_simulation(
    specs: Sequence[EVSpec],
    scheduler: Scheduler,
    scheduler_name: str,
    limits: StepLimits,
    departures_h: Mapping[str, float] | None = None,
    dt_h: float = DT_H,
) -> SimulationResult:
    """Run one scenario to completion and return per-step records and metrics.

    departures_h: actual departure per EV. Defaults to the declared departure
    (sigma = 0, the only case available before Phase 3).
    """
    states = {s.ev_id: EVState.from_spec(s) for s in specs}
    actual_h = {s.ev_id: s.declared_departure_h for s in specs}
    if departures_h is not None:
        actual_h.update(departures_h)
    windows = {s.ev_id: present_steps(s.arrival_h, actual_h[s.ev_id], dt_h) for s in specs}
    end_step = max(floor_step(t, dt_h) for t in actual_h.values())
    capacity_kw = limits.grid_max_kw + limits.solar_available_kw

    result = SimulationResult(scheduler_name=scheduler_name)
    for k in range(end_step):
        active = [
            st for ev_id, st in states.items() if k in windows[ev_id] and not st.is_target_reached()
        ]
        allocation = scheduler(active, capacity_kw, dt_h, k) if active else {}
        supply = dispatch_supply(sum(allocation.values()), limits.solar_available_kw)
        violations = check_step(allocation, {a.spec.ev_id: a.spec for a in active}, supply, limits)
        if violations:
            raise SimulationError(k, violations)
        for ev_id, power_kw in allocation.items():
            states[ev_id].apply_charging(power_kw, dt_h)
        result.steps.append(
            StepRecord(
                k=k,
                allocation_kw=allocation,
                supply=supply,
                soc_pct={ev_id: st.soc_pct for ev_id, st in states.items()},
                present={ev_id: k in windows[ev_id] for ev_id in states},
            )
        )

    for spec in specs:
        st = states[spec.ev_id]
        requested_kwh = spec.target_energy_kwh - spec.capacity_kwh * spec.initial_soc_pct / 100
        result.outcomes[spec.ev_id] = EVOutcome(
            ev_id=spec.ev_id,
            requested_kwh=requested_kwh,
            delivered_kwh=st.total_stored_kwh,
            unmet_kwh=st.energy_required_kwh(),
            final_soc_pct=st.soc_pct,
            met_target=st.energy_required_kwh() <= 1e-6 + ENERGY_TOL_KWH,
        )
    result.metrics = _summarise(result, limits, dt_h)
    return result


def _summarise(result: SimulationResult, limits: StepLimits, dt_h: float) -> dict[str, float]:
    outcomes = list(result.outcomes.values())
    grid_kw = [s.supply.grid_kw for s in result.steps]
    solar_used_kwh = sum(s.supply.solar_kw for s in result.steps) * dt_h
    solar_avail_kwh = limits.solar_available_kw * len(result.steps) * dt_h
    return {
        "ev_met_pct": 100 * sum(o.met_target for o in outcomes) / len(outcomes),
        "unmet_kwh": sum(o.unmet_kwh for o in outcomes),
        "peak_grid_kw": max(grid_kw, default=0.0),
        "grid_energy_kwh": sum(grid_kw) * dt_h,
        "solar_used_kwh": solar_used_kwh,
        "solar_utilization_pct": 100 * solar_used_kwh / solar_avail_kwh if solar_avail_kwh else 0.0,
        "jain_index": jain_index([min(1.0, o.delivered_kwh / o.requested_kwh) for o in outcomes]),
    }
