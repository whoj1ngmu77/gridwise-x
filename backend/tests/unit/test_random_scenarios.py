"""Random scenario generator: reproducible, valid, bays assigned by the A5 rule."""

import pytest

from app.electrical.battery import ChargerType
from app.simulation.random_scenarios import N_DC, N_EVS, random_scenario
from app.simulation.timegrid import DT_H


def test_same_seed_same_scenario():
    assert random_scenario(7, 0.2) == random_scenario(7, 0.2)
    assert random_scenario(7, 0.2) != random_scenario(8, 0.2)


@pytest.mark.parametrize("seed", range(20))
def test_scenarios_are_valid(seed):
    sc = random_scenario(seed, 0.3)
    assert len(sc.specs) == N_EVS
    assert sum(s.charger_type == ChargerType.DC for s in sc.specs) == N_DC
    for s in sc.specs:
        assert 0 <= s.arrival_h <= 1.0
        assert (s.arrival_h / DT_H) == pytest.approx(round(s.arrival_h / DT_H))  # on the grid
        assert s.target_soc_pct > s.initial_soc_pct
        assert sc.actual_departure_h[s.ev_id] > s.arrival_h
    assert set(sc.context) == {s.ev_id for s in sc.specs}


def test_dc_bays_go_to_the_highest_average_power_need():
    sc = random_scenario(3, 0.2)

    def avg_kw(s):
        energy = s.capacity_kwh * (s.target_soc_pct - s.initial_soc_pct) / 100
        return energy / (s.declared_departure_h - s.arrival_h)

    ranked = sorted(sc.specs, key=avg_kw, reverse=True)
    assert {s.charger_type for s in ranked[:N_DC]} == {ChargerType.DC}
