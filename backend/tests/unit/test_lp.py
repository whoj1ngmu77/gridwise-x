"""LP tests. The first is cross-checked against an independent SciPy/HiGHS model
from Phase 0 (minimum total conservative shortfall 6.27 kWh, EV-1 short 1.125 kWh)."""

import pulp
import pytest

from app.electrical.battery import EVState
from app.electrical.constraints import StepLimits, check_step, dispatch_supply
from app.optimization.lp import PEAK_AWARE_WEIGHTS, LPError, solve_lp
from app.simulation.scenarios import reference_ev_specs
from app.simulation.timegrid import DT_H, DeadlineSteps, deadlines_from_interval

SPECS = reference_ev_specs()
LIMITS = StepLimits(grid_max_kw=50.0, solar_available_kw=15.0)


def fresh_states() -> list[EVState]:
    return [EVState.from_spec(s) for s in SPECS]


def deadlines(lower: float, upper: float) -> dict[str, DeadlineSteps]:
    """Illustrative interval [lower*stay, upper*stay] around each declared stay."""
    return {
        s.ev_id: deadlines_from_interval(
            lower * s.declared_departure_h, s.declared_departure_h, upper * s.declared_departure_h
        )
        for s in SPECS
    }


def solve(dl, states=None, weights=None):
    kwargs = {"weights": weights} if weights else {}
    return solve_lp(states or fresh_states(), dl, 0, 50.0, 15.0, DT_H, **kwargs)


def test_matches_independent_phase0_check():
    """The Phase 0 check used the original spec weights, so this test does too."""
    r = solve(deadlines(0.75, 1.25), weights=PEAK_AWARE_WEIGHTS)
    assert r.status == "Optimal"
    assert sum(r.shortfall_conservative_kwh.values()) == pytest.approx(6.2685, abs=1e-3)
    assert r.shortfall_conservative_kwh["EV-1"] == pytest.approx(1.125, abs=1e-6)  # by hand
    assert r.fairness_z == pytest.approx(4.844 / 37.5, abs=1e-3)


def test_declared_deadlines_are_fully_feasible():
    r = solve(deadlines(1.0, 1.0))
    assert sum(r.shortfall_conservative_kwh.values()) == pytest.approx(0.0, abs=1e-6)
    assert sum(r.shortfall_nominal_kwh.values()) == pytest.approx(0.0, abs=1e-6)


def test_every_planned_step_respects_e1_to_e4():
    r = solve(deadlines(0.75, 1.25))
    specs = {s.ev_id: s for s in SPECS}
    for k in range(len(r.grid_kw)):
        alloc = {ev: plan[k] for ev, plan in r.plan_kw.items()}
        supply = dispatch_supply(sum(alloc.values()), LIMITS.solar_available_kw)
        assert check_step(alloc, specs, supply, LIMITS, tol_kw=1e-5) == []


def test_plan_never_overcharges():
    r = solve(deadlines(0.75, 1.25))
    for s in fresh_states():
        stored = sum(r.plan_kw[s.spec.ev_id]) * s.spec.efficiency * DT_H
        assert stored <= s.energy_required_kwh() + 1e-5


def test_full_ev_gets_no_power():
    states = fresh_states()
    ev4 = states[3]
    for _ in range(7):
        ev4.apply_charging(22, DT_H)
    ev4.apply_charging(6.0, DT_H)  # now exactly at target
    r = solve(deadlines(1.0, 1.0), states)
    assert r.allocation_kw["EV-4"] == 0.0


def test_grid_is_never_used_while_solar_is_left_over():
    r = solve(deadlines(0.75, 1.25))
    for grid_kw, solar_kw in zip(r.grid_kw, r.solar_kw, strict=True):
        if grid_kw > 1e-6:
            assert solar_kw == pytest.approx(15.0, abs=1e-6)


def test_peak_aware_weights_cover_a_small_load_from_solar_alone():
    only_ev4 = [EVState.from_spec(SPECS[3])]  # 13.3 kWh facility-side over 18 steps
    r = solve_lp(only_ev4, deadlines(1.0, 1.0), 0, 50.0, 15.0, DT_H, PEAK_AWARE_WEIGHTS)
    assert sum(r.grid_kw) == pytest.approx(0.0, abs=1e-6)


def test_deadline_in_the_past_is_rejected():
    bad = {s.ev_id: DeadlineSteps(0, 12, 15) for s in SPECS}
    with pytest.raises(LPError):
        solve(bad)


HIGHS_MISSING = not pulp.HiGHS(msg=False).available()


@pytest.mark.parametrize(
    "solver",
    [
        "cbc",
        pytest.param(
            "highs",
            marks=pytest.mark.skipif(HIGHS_MISSING, reason="highspy not installed (optional)"),
        ),
    ],
)
def test_both_solvers_reach_the_same_optimum(solver):
    r = solve_lp(
        fresh_states(), deadlines(0.75, 1.25), 0, 50.0, 15.0, DT_H, PEAK_AWARE_WEIGHTS, solver
    )
    assert r.status == "Optimal"
    assert sum(r.shortfall_conservative_kwh.values()) == pytest.approx(6.2685, abs=1e-3)


def test_unknown_solver_is_rejected():
    with pytest.raises(ValueError):
        solve_lp(fresh_states(), deadlines(1.0, 1.0), 0, 50.0, 15.0, DT_H, solver="gurobi")


def test_urgency_serves_the_earlier_deadline_first():
    """Same need, 10 kW for both: with urgency, the car due at step 24 charges first."""
    from dataclasses import replace

    from app.optimization.lp import DEFAULT_WEIGHTS

    base = SPECS[3]  # an AC car
    a = base.model_copy(update={"ev_id": "A", "capacity_kwh": 60.0, "initial_soc_pct": 20.0,
                                "target_soc_pct": 35.0})  # fmt: skip
    b = a.model_copy(update={"ev_id": "B"})
    states = [EVState.from_spec(a), EVState.from_spec(b)]
    dl = {"A": DeadlineSteps(24, 24, 24), "B": DeadlineSteps(36, 36, 36)}
    w = replace(DEFAULT_WEIGHTS, urgency=0.5)
    r = solve_lp(states, dl, 0, 10.0, 0.0, DT_H, w, "cbc")
    assert r.allocation_kw["A"] == pytest.approx(10.0, abs=1e-5)
    assert r.allocation_kw["B"] == pytest.approx(0.0, abs=1e-5)
    assert sum(r.shortfall_conservative_kwh.values()) == pytest.approx(0.0, abs=1e-6)
