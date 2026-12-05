"""Time discretization, deadline promotion and laxity (spec v0.2, section A8).

Step k covers the interval [k*dt, (k+1)*dt). All times are in hours.
Deadlines are rounded DOWN (only fully completed steps count) and arrivals
UP (a car must be present for the whole step), so rounding is always
conservative and loses at most one step.
"""

import math
from dataclasses import dataclass

from app.electrical.battery import EVState

DT_H = 5 / 60  # spec: 5-minute steps
_EPS = 1e-9  # guards against float noise such as 0.75/(1/12) = 8.999999999


def floor_step(t_h: float, dt_h: float = DT_H) -> int:
    """Index of the first step that STARTS at or after t (deadline rounding)."""
    return math.floor(t_h / dt_h + _EPS)


def ceil_step(t_h: float, dt_h: float = DT_H) -> int:
    """First full step at or after t (arrival rounding)."""
    return math.ceil(t_h / dt_h - _EPS)


def present_steps(arrival_h: float, departure_h: float, dt_h: float = DT_H) -> range:
    """Steps during which a car can charge: k_a <= k < k_d (may be empty)."""
    return range(ceil_step(arrival_h, dt_h), floor_step(departure_h, dt_h))


@dataclass(frozen=True)
class DeadlineSteps:
    """Exclusive end steps: charging counts toward a deadline for k < k_x."""

    tau: int  # conservative deadline (from lower bound L)
    nu: int  # nominal deadline (from point prediction y_hat)
    horizon: int  # last allowed charging step + 1 (from upper bound U)


def deadlines_from_interval(
    lower_h: float, point_h: float, upper_h: float, dt_h: float = DT_H
) -> DeadlineSteps:
    """Convert absolute interval times [L, y_hat, U] into step deadlines."""
    if not lower_h <= point_h <= upper_h:
        raise ValueError(f"need L <= y_hat <= U, got {lower_h}, {point_h}, {upper_h}")
    return DeadlineSteps(
        tau=floor_step(lower_h, dt_h),
        nu=floor_step(point_h, dt_h),
        horizon=floor_step(upper_h, dt_h),
    )


def promote_deadlines(d: DeadlineSteps, k_now: int) -> tuple[DeadlineSteps, list[str]]:
    """Spec A8 ladder for a car still present after a deadline has passed.

    Returns the updated deadlines and a log of promotions applied.
    """
    tau, nu, horizon = d.tau, d.nu, d.horizon
    log: list[str] = []
    if tau <= k_now:
        tau = nu
        log.append("tau->nu")
    if nu <= k_now:
        tau = nu = horizon
        log.append("nu->horizon")
    if horizon <= k_now:
        tau = nu = horizon = k_now + 1
        log.append("overstay")
    return DeadlineSteps(tau=tau, nu=nu, horizon=horizon), log


def laxity_h(state: EVState, deadline_step: int, k_now: int, dt_h: float = DT_H) -> float:
    """Slack time (h) = time left - minimum time to finish at full power.

    Negative laxity means the EV cannot reach its target by this deadline
    even if it gets its full charger power from now on.
    """
    time_left_h = (deadline_step - k_now) * dt_h
    min_time_h = state.energy_required_kwh() / (state.spec.efficiency * state.spec.max_power_kw)
    return time_left_h - min_time_h
