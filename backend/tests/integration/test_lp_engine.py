"""LP scheduler inside the engine: clean runs, peak shaving, the oracle bound."""

import pytest

from app.electrical.constraints import StepLimits
from app.optimization.baselines import earliest_deadline_first
from app.optimization.lp import PEAK_AWARE_WEIGHTS
from app.optimization.lp_scheduler import LPScheduler, declared_deadlines, oracle_deadlines
from app.simulation.departures import reference_actual_departures
from app.simulation.engine import run_simulation
from app.simulation.scenarios import reference_ev_specs

LIMITS = StepLimits(grid_max_kw=50.0, solar_available_kw=15.0)
SPECS = reference_ev_specs()


def test_lp_d_energy_first_meets_every_target_at_sigma_zero():
    lp = LPScheduler(declared_deadlines, LIMITS)
    r = run_simulation(SPECS, lp, "LP-D", LIMITS)
    assert r.metrics["ev_met_pct"] == 100.0
    assert r.metrics["unmet_kwh"] == pytest.approx(0.0, abs=1e-5)
    assert lp.fallbacks == 0


def test_peak_aware_weights_shave_the_peak_at_sigma_zero():
    lp = LPScheduler(declared_deadlines, LIMITS, PEAK_AWARE_WEIGHTS)
    r = run_simulation(SPECS, lp, "LP-D peak-aware", LIMITS)
    assert r.metrics["unmet_kwh"] == pytest.approx(0.0, abs=1e-5)
    assert r.metrics["peak_grid_kw"] < 40.0  # EDF peaks at 50 kW on the same scenario


def test_oracle_cannot_beat_physics_for_an_early_departure():
    deps = {"EV-1": 0.75}
    lp = LPScheduler(
        oracle_deadlines({s.ev_id: deps.get(s.ev_id, s.declared_departure_h) for s in SPECS}),
        LIMITS,
    )
    r = run_simulation(SPECS, lp, "LP-O", LIMITS, departures_h=deps)
    assert r.outcomes["EV-1"].unmet_kwh == pytest.approx(1.125, abs=1e-5)  # charger-limited


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_oracle_is_never_worse_than_edf(seed):
    deps = reference_actual_departures(SPECS, sigma=0.3, seed=seed)
    edf = run_simulation(SPECS, earliest_deadline_first, "EDF", LIMITS, departures_h=deps)
    lp_o = run_simulation(
        SPECS, LPScheduler(oracle_deadlines(deps), LIMITS), "LP-O", LIMITS, departures_h=deps
    )
    assert lp_o.metrics["unmet_kwh"] <= edf.metrics["unmet_kwh"] + 1e-5
