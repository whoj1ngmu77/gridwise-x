"""Electrical constraint checks E1-E4 (spec v0.2, section A4).

This is the core of the Grid Guardian agent: it inspects a proposed
allocation for ONE time step and reports every violation it finds.
It never modifies the allocation; deciding what to do is someone else's job.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from app.electrical.battery import EVSpec

GUARDIAN_TOL_KW = 1e-6  # spec A10: validation tolerance


@dataclass(frozen=True)
class SupplyDispatch:
    """How the facility's total charging power is supplied in one step (kW)."""

    grid_kw: float
    solar_kw: float  # solar actually used
    curtailed_kw: float  # solar available but not used (no export)


@dataclass(frozen=True)
class StepLimits:
    """Facility limits for one step (kW)."""

    grid_max_kw: float
    solar_available_kw: float


@dataclass(frozen=True)
class Violation:
    constraint: str  # "E1".."E4" or "UNKNOWN_EV"
    subject: str  # ev_id or "facility"
    value: float
    limit: float
    message: str


def dispatch_supply(total_kw: float, solar_available_kw: float) -> SupplyDispatch:
    """Solar-first dispatch: use free solar before importing from the grid.

    Does NOT enforce the grid limit; a total above grid_max + solar shows up
    as an E3 violation when checked, instead of being hidden here.
    """
    solar_kw = min(max(total_kw, 0.0), solar_available_kw)
    grid_kw = total_kw - solar_kw
    return SupplyDispatch(
        grid_kw=grid_kw, solar_kw=solar_kw, curtailed_kw=solar_available_kw - solar_kw
    )


def check_step(
    allocation_kw: Mapping[str, float],
    specs: Mapping[str, EVSpec],
    supply: SupplyDispatch,
    limits: StepLimits,
    tol_kw: float = GUARDIAN_TOL_KW,
) -> list[Violation]:
    """Return ALL violations of E1-E4 for one step (empty list = valid)."""
    violations: list[Violation] = []

    # E1: 0 <= P_i <= P̄_i for every EV
    for ev_id, power_kw in allocation_kw.items():
        spec = specs.get(ev_id)
        if spec is None:
            violations.append(
                Violation("UNKNOWN_EV", ev_id, power_kw, 0.0, f"{ev_id} is not connected")
            )
            continue
        if power_kw < -tol_kw:
            violations.append(
                Violation("E1", ev_id, power_kw, 0.0, f"{ev_id}: negative power {power_kw:.3f} kW")
            )
        elif power_kw > spec.max_power_kw + tol_kw:
            violations.append(
                Violation(
                    "E1",
                    ev_id,
                    power_kw,
                    spec.max_power_kw,
                    f"{ev_id}: {power_kw:.3f} kW > limit {spec.max_power_kw:.3f} kW",
                )
            )

    # E2: power balance  sum(P_i) = P_grid + P_solar
    total_kw = sum(allocation_kw.values())
    supplied_kw = supply.grid_kw + supply.solar_kw
    if abs(total_kw - supplied_kw) > tol_kw:
        violations.append(
            Violation(
                "E2",
                "facility",
                total_kw,
                supplied_kw,
                f"demand {total_kw:.3f} kW != supply {supplied_kw:.3f} kW",
            )
        )

    # E3: 0 <= P_grid <= P_grid_max (no export)
    if supply.grid_kw < -tol_kw:
        violations.append(
            Violation(
                "E3", "facility", supply.grid_kw, 0.0, f"grid export {supply.grid_kw:.3f} kW"
            )
        )
    elif supply.grid_kw > limits.grid_max_kw + tol_kw:
        violations.append(
            Violation(
                "E3",
                "facility",
                supply.grid_kw,
                limits.grid_max_kw,
                f"grid import {supply.grid_kw:.3f} kW > limit {limits.grid_max_kw:.3f} kW",
            )
        )

    # E4: 0 <= P_solar <= P_solar_available
    if supply.solar_kw < -tol_kw or supply.solar_kw > limits.solar_available_kw + tol_kw:
        violations.append(
            Violation(
                "E4",
                "facility",
                supply.solar_kw,
                limits.solar_available_kw,
                f"solar used {supply.solar_kw:.3f} kW outside "
                f"[0, {limits.solar_available_kw:.3f}] kW",
            )
        )

    return violations
