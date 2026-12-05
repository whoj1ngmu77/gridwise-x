"""Battery model tests. Expected values are the hand derivations from spec v0.2."""

import pytest
from pydantic import ValidationError

from app.electrical.battery import ChargerType, ChargingError, EVSpec, EVState
from app.simulation.scenarios import reference_ev_specs

DT_H = 5 / 60  # one 5-minute step


def make_spec(**overrides) -> EVSpec:
    """EV-1 by default; override any field for other cases."""
    fields = {
        "ev_id": "EV-T",
        "capacity_kwh": 60,
        "initial_soc_pct": 20,
        "target_soc_pct": 80,
        "charger_type": ChargerType.DC,
        "charger_rating_kw": 50,
        "efficiency": 0.93,
        "arrival_h": 0.0,
        "declared_departure_h": 1.0,
    }
    fields.update(overrides)
    return EVSpec(**fields)


def make_ev4() -> EVState:
    return EVState.from_spec(
        make_spec(
            capacity_kwh=40,
            initial_soc_pct=60,
            target_soc_pct=90,
            charger_type=ChargerType.AC,
            charger_rating_kw=22,
            efficiency=0.90,
            declared_departure_h=1.5,
        )
    )


# ---- energy requirements -------------------------------------------------


def test_ev1_energy_required_battery_and_facility_side():
    ev1 = EVState.from_spec(make_spec())
    assert ev1.energy_required_kwh() == pytest.approx(36.0)
    assert ev1.facility_energy_required_kwh() == pytest.approx(38.7097, abs=1e-4)


def test_reference_scenario_totals():
    states = [EVState.from_spec(s) for s in reference_ev_specs()]
    assert sum(s.energy_required_kwh() for s in states) == pytest.approx(140.5)
    assert sum(s.facility_energy_required_kwh() for s in states) == pytest.approx(
        153.925, abs=1e-3
    )


# ---- applying charging ---------------------------------------------------


def test_ev1_one_full_power_step():
    ev1 = EVState.from_spec(make_spec())
    step = ev1.apply_charging(50, DT_H)
    assert step.drawn_kwh == pytest.approx(50 / 12)
    assert step.stored_kwh == pytest.approx(3.875)
    assert ev1.soc_pct == pytest.approx(26.4583, abs=1e-4)


def test_ev1_conservative_deadline_shortfall():
    """Nine full-power steps (45 min) store 34.875 kWh, so u1 = 1.125 kWh."""
    ev1 = EVState.from_spec(make_spec())
    for _ in range(9):
        ev1.apply_charging(50, DT_H)
    assert ev1.total_stored_kwh == pytest.approx(34.875)
    assert ev1.soc_pct == pytest.approx(78.125)
    assert ev1.energy_required_kwh() == pytest.approx(1.125)


def test_energy_conservation_over_varied_steps():
    ev4 = make_ev4()
    initial_kwh = ev4.energy_kwh
    for power_kw in [22, 0, 15.5, 8, 0.25, 22]:
        ev4.apply_charging(power_kw, DT_H)
    assert ev4.total_drawn_kwh == pytest.approx(
        ev4.total_stored_kwh + ev4.total_loss_kwh, abs=1e-9
    )
    assert ev4.energy_kwh - initial_kwh == pytest.approx(ev4.total_stored_kwh, abs=1e-9)


def test_exact_fill_reaches_target():
    """EV-4: 7 full steps store 11.55 kWh; 6 kW for one step stores the last 0.45."""
    ev4 = make_ev4()
    for _ in range(7):
        ev4.apply_charging(22, DT_H)
    ev4.apply_charging(6.0, DT_H)
    assert ev4.is_target_reached()
    assert ev4.soc_pct == pytest.approx(90.0)


# ---- rejections ----------------------------------------------------------


def test_overcharge_rejected_and_state_unchanged():
    ev4 = make_ev4()
    for _ in range(7):
        ev4.apply_charging(22, DT_H)
    before_kwh = ev4.energy_kwh
    with pytest.raises(ChargingError, match="overcharge"):
        ev4.apply_charging(22, DT_H)  # would store 1.65 kWh, only 0.45 needed
    assert ev4.energy_kwh == before_kwh


@pytest.mark.parametrize("power_kw", [-1.0, 51.0])
def test_power_outside_limits_rejected(power_kw):
    ev1 = EVState.from_spec(make_spec())
    with pytest.raises(ChargingError):
        ev1.apply_charging(power_kw, DT_H)


def test_non_positive_dt_rejected():
    ev1 = EVState.from_spec(make_spec())
    with pytest.raises(ChargingError):
        ev1.apply_charging(10, 0)


def test_vehicle_acceptance_caps_power():
    spec = make_spec(
        charger_type=ChargerType.AC, charger_rating_kw=22, vehicle_max_kw=11, efficiency=0.9
    )
    assert spec.max_power_kw == 11
    with pytest.raises(ChargingError):
        EVState.from_spec(spec).apply_charging(15, DT_H)


@pytest.mark.parametrize(
    "overrides",
    [
        {"target_soc_pct": 20},  # target equal to initial
        {"initial_soc_pct": 90},  # target below initial
        {"declared_departure_h": 0.0},  # departs at arrival
        {"capacity_kwh": 5},  # below 10 kWh
        {"efficiency": 1.2},  # above 1
        {"charger_rating_kw": 0},  # not positive
    ],
)
def test_invalid_specs_rejected(overrides):
    with pytest.raises(ValidationError):
        make_spec(**overrides)


def test_spec_is_immutable():
    spec = make_spec()
    with pytest.raises(ValidationError):
        spec.capacity_kwh = 70
