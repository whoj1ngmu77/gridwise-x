"""Baseline scheduler tests. Step-0 values are hand-computed for the reference scenario."""

import pytest

from app.electrical.battery import EVState
from app.optimization.baselines import (
    BASELINES,
    earliest_deadline_first,
    equal_share,
    request_kw,
    uncontrolled,
)
from app.simulation.metrics import jain_index
from app.simulation.scenarios import reference_ev_specs
from app.simulation.timegrid import DT_H

CAPACITY_KW = 65.0  # 50 kW grid + 15 kW solar


def fresh_states() -> list[EVState]:
    return [EVState.from_spec(s) for s in reference_ev_specs()]


def by_id(states: list[EVState]) -> dict[str, EVState]:
    return {s.spec.ev_id: s for s in states}


# ---- request -------------------------------------------------------------


def test_request_is_charger_limit_when_far_from_target():
    assert request_kw(by_id(fresh_states())["EV-1"], DT_H) == 50.0


def test_request_shrinks_near_target():
    ev4 = by_id(fresh_states())["EV-4"]
    for _ in range(7):
        ev4.apply_charging(22, DT_H)  # 0.45 kWh left
    assert request_kw(ev4, DT_H) == pytest.approx(6.0)


# ---- step 0 of the reference scenario, by hand ---------------------------


def test_edf_step0():
    """Order by declared departure: EV-1 (1 h) then EV-4 (1.5 h) take all 65 kW."""
    alloc = earliest_deadline_first(fresh_states(), CAPACITY_KW, DT_H)
    assert alloc == pytest.approx({"EV-1": 50, "EV-4": 15, "EV-2": 0, "EV-3": 0, "EV-5": 0})


def test_equal_share_step0():
    """Every request >= 13 kW, so all five get 65/5 = 13 kW."""
    alloc = equal_share(fresh_states(), CAPACITY_KW, DT_H)
    assert alloc == pytest.approx(dict.fromkeys(["EV-1", "EV-2", "EV-3", "EV-4", "EV-5"], 13.0))


def test_uncontrolled_step0_scales_proportionally():
    """Requests 50+50+22+22+22 = 166 kW, scaled by 65/166."""
    alloc = uncontrolled(fresh_states(), CAPACITY_KW, DT_H)
    assert alloc["EV-1"] == pytest.approx(50 * 65 / 166)
    assert alloc["EV-3"] == pytest.approx(22 * 65 / 166)
    assert sum(alloc.values()) == pytest.approx(CAPACITY_KW)


def test_equal_share_redistributes_unused_power():
    states = fresh_states()
    ev4 = by_id(states)["EV-4"]
    for _ in range(7):
        ev4.apply_charging(22, DT_H)  # EV-4 can only use 6 kW now
    alloc = equal_share(states, CAPACITY_KW, DT_H)
    assert alloc["EV-4"] == pytest.approx(6.0)
    assert alloc["EV-1"] == pytest.approx((65 - 6) / 4)


@pytest.mark.parametrize("name", list(BASELINES))
@pytest.mark.parametrize("capacity_kw", [0.0, 10.0, 65.0, 500.0])
def test_baselines_respect_capacity_and_requests(name, capacity_kw):
    states = fresh_states()
    alloc = BASELINES[name](states, capacity_kw, DT_H)
    assert sum(alloc.values()) <= capacity_kw + 1e-9
    for s in states:
        assert 0 <= alloc[s.spec.ev_id] <= request_kw(s, DT_H) + 1e-9


# ---- Jain's index --------------------------------------------------------


@pytest.mark.parametrize(
    ("values", "expected"),
    [([1, 1, 1], 1.0), ([1, 0, 0, 0], 0.25), ([0.5, 0.5], 1.0), ([0, 0], 1.0)],
)
def test_jain_index(values, expected):
    assert jain_index(values) == pytest.approx(expected)


def test_jain_index_rejects_empty():
    with pytest.raises(ValueError):
        jain_index([])
