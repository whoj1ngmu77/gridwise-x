"""Discretization tests. Expected values are the spec v0.2 Part B hand derivations."""

import pytest

from app.electrical.battery import EVState
from app.simulation.scenarios import reference_ev_specs
from app.simulation.timegrid import (
    DT_H,
    DeadlineSteps,
    ceil_step,
    deadlines_from_interval,
    floor_step,
    laxity_h,
    present_steps,
    promote_deadlines,
)

STATES = {s.ev_id: EVState.from_spec(s) for s in reference_ev_specs()}


def fresh(ev_id: str) -> EVState:
    return EVState.from_spec(STATES[ev_id].spec)


# ---- rounding ------------------------------------------------------------


@pytest.mark.parametrize(
    ("t_h", "expected"),
    [
        (0.75, 9),  # EV-1 lower bound
        (1.0, 12),
        (1.25, 15),
        (1.125, 13),  # EV-4 lower bound: 67.5 min -> 65 min
        (1.875, 22),
        (1.5, 18),  # EV-2 lower bound: exactly on a boundary
        (9 * (1 / 12), 9),  # float-noise guard
    ],
)
def test_floor_step(t_h, expected):
    assert floor_step(t_h) == expected


@pytest.mark.parametrize(("t_h", "expected"), [(0.0, 0), (0.1, 2), (1 / 12, 1)])
def test_ceil_step_for_arrivals(t_h, expected):
    assert ceil_step(t_h) == expected


def test_present_steps_rounds_conservatively():
    assert present_steps(0.0, 0.95) == range(0, 11)  # leaves during step 11
    assert len(present_steps(0.5, 0.55)) == 0  # stay shorter than one full step


# ---- deadlines -----------------------------------------------------------


def test_ev1_interval_to_steps():
    assert deadlines_from_interval(0.75, 1.0, 1.25) == DeadlineSteps(9, 12, 15)


def test_ev4_interval_to_steps():
    assert deadlines_from_interval(1.125, 1.5, 1.875) == DeadlineSteps(13, 18, 22)


def test_unordered_interval_rejected():
    with pytest.raises(ValueError):
        deadlines_from_interval(1.0, 0.75, 1.25)


# ---- promotion ladder ----------------------------------------------------

EV1_DEADLINES = DeadlineSteps(9, 12, 15)


@pytest.mark.parametrize(
    ("k_now", "expected", "log"),
    [
        (0, DeadlineSteps(9, 12, 15), []),
        (8, DeadlineSteps(9, 12, 15), []),
        (9, DeadlineSteps(12, 12, 15), ["tau->nu"]),  # survived past L
        (12, DeadlineSteps(15, 15, 15), ["tau->nu", "nu->horizon"]),
        (15, DeadlineSteps(16, 16, 16), ["tau->nu", "nu->horizon", "overstay"]),
    ],
)
def test_deadline_promotion(k_now, expected, log):
    assert promote_deadlines(EV1_DEADLINES, k_now) == (expected, log)


# ---- laxity --------------------------------------------------------------


@pytest.mark.parametrize(
    ("ev_id", "tau_step", "expected_min"),
    [
        ("EV-1", 9, -1.4516),  # infeasible at conservative deadline
        ("EV-2", 18, 57.7419),  # your self-check
        ("EV-4", 13, 28.6364),
    ],
)
def test_laxity_reference_values(ev_id, tau_step, expected_min):
    assert laxity_h(fresh(ev_id), tau_step, k_now=0) * 60 == pytest.approx(expected_min, abs=1e-3)


def test_full_power_keeps_laxity_constant():
    """Charging at P_max consumes time and need at the same rate."""
    ev1 = fresh("EV-1")
    before = laxity_h(ev1, 9, k_now=0)
    ev1.apply_charging(50, DT_H)
    assert laxity_h(ev1, 9, k_now=1) == pytest.approx(before)


def test_idle_step_reduces_laxity_by_one_step():
    ev1 = fresh("EV-1")
    before = laxity_h(ev1, 12, k_now=0)
    assert laxity_h(ev1, 12, k_now=1) == pytest.approx(before - DT_H)
