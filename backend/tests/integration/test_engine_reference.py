"""End-to-end runs of the reference scenario through the engine."""

import pytest

from app.electrical.constraints import StepLimits
from app.optimization.baselines import BASELINES, earliest_deadline_first
from app.simulation.engine import SimulationError, run_simulation
from app.simulation.scenarios import reference_ev_specs

LIMITS = StepLimits(grid_max_kw=50.0, solar_available_kw=15.0)
SPECS = reference_ev_specs()


@pytest.mark.parametrize("name", list(BASELINES))
def test_baseline_runs_cleanly_and_conserves_energy(name):
    result = run_simulation(SPECS, BASELINES[name], name, LIMITS)
    supplied_kwh = result.metrics["grid_energy_kwh"] + result.metrics["solar_used_kwh"]
    drawn_kwh = sum(
        result.outcomes[s.ev_id].delivered_kwh / s.efficiency for s in SPECS
    )  # facility-side = battery-side / η
    assert supplied_kwh == pytest.approx(drawn_kwh, abs=1e-9)
    assert result.metrics["peak_grid_kw"] <= LIMITS.grid_max_kw + 1e-6


def test_edf_meets_every_target_when_departures_are_declared():
    """Agrees with the independent LP check: zero minimum shortfall at declared deadlines."""
    result = run_simulation(SPECS, earliest_deadline_first, "B3", LIMITS)
    assert result.metrics["ev_met_pct"] == 100.0
    assert result.metrics["unmet_kwh"] == pytest.approx(0.0, abs=1e-6)
    supplied = result.metrics["grid_energy_kwh"] + result.metrics["solar_used_kwh"]
    assert supplied == pytest.approx(153.925, abs=1e-3)  # facility-side total from A11


def test_early_departure_ev1_leaves_hand_derived_shortfall():
    """EV-1 leaves at 45 min; EDF gives it 50 kW for 9 steps: 36 - 34.875 = 1.125 kWh."""
    result = run_simulation(
        SPECS, earliest_deadline_first, "B3", LIMITS, departures_h={"EV-1": 0.75}
    )
    ev1 = result.outcomes["EV-1"]
    assert ev1.unmet_kwh == pytest.approx(1.125)
    assert ev1.final_soc_pct == pytest.approx(78.125)
    assert not ev1.met_target


def test_engine_rejects_schedule_that_breaks_e1():
    def greedy(active, capacity_kw, dt_h, k):
        return {s.spec.ev_id: 100.0 for s in active}  # above every charger rating

    with pytest.raises(SimulationError) as err:
        run_simulation(SPECS, greedy, "bad", LIMITS)
    assert err.value.k == 0
    assert {v.constraint for v in err.value.violations} >= {"E1", "E3"}
