"""Constraint checker tests: each test breaks exactly one rule on purpose."""

import pytest

from app.electrical.battery import EVState
from app.electrical.constraints import (
    StepLimits,
    SupplyDispatch,
    check_step,
    dispatch_supply,
)
from app.simulation.scenarios import reference_ev_specs

DT_H = 5 / 60
LIMITS = StepLimits(grid_max_kw=50.0, solar_available_kw=15.0)  # reference facility
SPECS = {s.ev_id: s for s in reference_ev_specs()}


def allocation(**powers_kw: float) -> dict[str, float]:
    """Full allocation for all 5 EVs; unspecified EVs get 0 kW. EV_1 -> 'EV-1'."""
    alloc = dict.fromkeys(SPECS, 0.0)
    alloc.update({k.replace("_", "-"): v for k, v in powers_kw.items()})
    return alloc


def constraints_hit(violations) -> list[str]:
    return sorted(v.constraint for v in violations)


# ---- solar-first dispatch ------------------------------------------------


def test_dispatch_uses_solar_first():
    d = dispatch_supply(total_kw=10.0, solar_available_kw=15.0)
    assert (d.solar_kw, d.grid_kw, d.curtailed_kw) == (10.0, 0.0, 5.0)


def test_dispatch_at_full_facility_capacity():
    d = dispatch_supply(total_kw=65.0, solar_available_kw=15.0)
    assert (d.solar_kw, d.grid_kw, d.curtailed_kw) == (15.0, 50.0, 0.0)


# ---- valid step ----------------------------------------------------------


def test_valid_full_capacity_step_has_no_violations():
    alloc = allocation(EV_1=50.0, EV_3=15.0)  # first-steps pattern from the LP check
    supply = dispatch_supply(sum(alloc.values()), LIMITS.solar_available_kw)
    assert check_step(alloc, SPECS, supply, LIMITS) == []


def test_float_noise_within_tolerance_is_accepted():
    alloc = allocation(EV_1=50.0 + 1e-9, EV_4=-1e-9)
    supply = dispatch_supply(sum(alloc.values()), LIMITS.solar_available_kw)
    assert check_step(alloc, SPECS, supply, LIMITS) == []


# ---- one violation each --------------------------------------------------


def test_e1_ac_charger_over_rating():
    alloc = allocation(EV_3=25.0)  # EV-3 is on a 22 kW AC charger
    supply = dispatch_supply(25.0, LIMITS.solar_available_kw)
    violations = check_step(alloc, SPECS, supply, LIMITS)
    assert constraints_hit(violations) == ["E1"]
    assert violations[0].subject == "EV-3"
    assert violations[0].limit == 22.0


def test_e1_negative_power():
    alloc = allocation(EV_2=-5.0, EV_1=10.0)
    supply = dispatch_supply(5.0, LIMITS.solar_available_kw)
    assert constraints_hit(check_step(alloc, SPECS, supply, LIMITS)) == ["E1"]


def test_e2_power_imbalance():
    alloc = allocation(EV_1=50.0, EV_3=15.0)  # demand 65 kW
    supply = SupplyDispatch(grid_kw=40.0, solar_kw=15.0, curtailed_kw=0.0)  # only 55 kW
    assert constraints_hit(check_step(alloc, SPECS, supply, LIMITS)) == ["E2"]


def test_e3_grid_import_over_limit():
    alloc = allocation(EV_1=50.0, EV_3=20.0)  # 70 kW > 65 kW facility capacity
    supply = dispatch_supply(70.0, LIMITS.solar_available_kw)  # grid would be 55 kW
    violations = check_step(alloc, SPECS, supply, LIMITS)
    assert constraints_hit(violations) == ["E3"]
    assert violations[0].value == pytest.approx(55.0)


def test_e3_grid_export_not_allowed():
    alloc = allocation(EV_4=5.0)
    supply = SupplyDispatch(grid_kw=-10.0, solar_kw=15.0, curtailed_kw=0.0)
    assert constraints_hit(check_step(alloc, SPECS, supply, LIMITS)) == ["E3"]


def test_e4_solar_over_available():
    alloc = allocation(EV_1=40.0)
    supply = SupplyDispatch(grid_kw=20.0, solar_kw=20.0, curtailed_kw=0.0)  # only 15 exists
    assert constraints_hit(check_step(alloc, SPECS, supply, LIMITS)) == ["E4"]


def test_unknown_ev_reported():
    alloc = allocation(EV_1=10.0) | {"EV-9": 5.0}
    supply = dispatch_supply(15.0, LIMITS.solar_available_kw)
    assert constraints_hit(check_step(alloc, SPECS, supply, LIMITS)) == ["UNKNOWN_EV"]


def test_all_violations_reported_together():
    """The Guardian reports everything at once, not just the first problem."""
    alloc = allocation(EV_3=30.0, EV_4=30.0, EV_1=50.0)  # 110 kW
    supply = SupplyDispatch(grid_kw=80.0, solar_kw=20.0, curtailed_kw=0.0)  # 100 kW
    assert constraints_hit(check_step(alloc, SPECS, supply, LIMITS)) == [
        "E1",
        "E1",
        "E2",
        "E3",
        "E4",
    ]


# ---- facility-level energy conservation ----------------------------------


def test_facility_energy_conservation_over_steps():
    """Energy from grid + solar equals energy stored in batteries + losses."""
    states = {s.ev_id: EVState.from_spec(s) for s in reference_ev_specs()}
    supplied_kwh = 0.0
    for alloc in [
        allocation(EV_1=50.0, EV_4=15.0),
        allocation(EV_1=50.0, EV_3=15.0),
        allocation(EV_2=30.0, EV_3=22.0, EV_5=13.0),
    ]:
        supply = dispatch_supply(sum(alloc.values()), LIMITS.solar_available_kw)
        assert check_step(alloc, SPECS, supply, LIMITS) == []
        for ev_id, power_kw in alloc.items():
            states[ev_id].apply_charging(power_kw, DT_H)
        supplied_kwh += (supply.grid_kw + supply.solar_kw) * DT_H

    stored_kwh = sum(s.total_stored_kwh for s in states.values())
    loss_kwh = sum(s.total_loss_kwh for s in states.values())
    assert supplied_kwh == pytest.approx(stored_kwh + loss_kwh, abs=1e-9)
    assert supplied_kwh == pytest.approx(65.0 * 3 * DT_H)  # 16.25 kWh
