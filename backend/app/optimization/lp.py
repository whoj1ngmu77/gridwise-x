"""Charging LP, one receding-horizon step (spec v0.2, section A9).

Decision variables (k = step offset from now, i = EV):
  P[i,k]  facility-side charging power (kW)      Pg[k], Ps[k]  grid / solar (kW)
  u[i]    shortfall at the conservative deadline   v[i]  shortfall at the nominal deadline
  z       worst normalised conservative shortfall  G     peak grid import (kW)

  min  1000*sum(u) + 100*sum(v) + 10*z + sum(Pg)*dt + 0.1*G + 0.05 * sum(k * P)
       + wU * sum(k / tau_i * P)   (urgency, D10: earlier conservative deadline -> served first)
  O1   sum_{k<tau} eta*P*dt + u_i >= E_req,i
  O2   sum_{k<nu}  eta*P*dt + v_i >= E_req,i
  O3   sum_{k<H}   eta*P*dt       <= E_req,i      (no overcharging)
  O4   u_i <= z * E_req,i                         (worst-case fairness)
  O5   Pg[k] <= G                                 (peak tracking)
  E1-E4 as bounds and the power-balance equality.

Solar is a persistence forecast: today's value is assumed for the whole horizon.
"""

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import pulp

from app.electrical.battery import ENERGY_TOL_KWH, EVState
from app.optimization.baselines import request_kw
from app.simulation.timegrid import DeadlineSteps

CLEANUP_TOL_KW = 1e-5  # solver round-off we may clean; anything larger is an error


def make_solver(name: str = "auto") -> pulp.LpSolver:
    """HiGHS runs inside Python (fast); CBC starts a new process per solve (slower).
    "auto" picks HiGHS when installed (pulp[highs]), else CBC. Same LP, same optimum."""
    if name == "auto":
        name = "highs" if pulp.HiGHS(msg=False).available() else "cbc"
    if name == "highs":
        return pulp.HiGHS(msg=False)
    if name == "cbc":
        return pulp.COIN_CMD(msg=False)
    raise ValueError(f"unknown solver {name!r}: use 'auto', 'highs' or 'cbc'")


class LPError(RuntimeError):
    """The solver did not return an optimal solution, or returned an invalid one."""


@dataclass(frozen=True)
class LPWeights:
    conservative: float = 1000.0  # w1, per kWh short at the conservative deadline
    nominal: float = 100.0  # w2, per kWh short at the nominal deadline
    fairness: float = 10.0  # w3, on z
    grid_energy: float = 1.0  # w4, per kWh imported
    peak: float = 0.1  # w5, per kW of peak import (D8: energy-first)
    early: float = 0.05  # prefers charging sooner, hedging early departures (D8)
    urgency: float = 0.0  # EDF-like ordering: cost k / tau_i per kW (D10); 0 = off


DEFAULT_WEIGHTS = LPWeights()  # energy-first (decision D8)
PEAK_AWARE_WEIGHTS = LPWeights(peak=1.0, early=1e-4)  # spec v0.2 original weights


@dataclass(frozen=True)
class LPResult:
    status: str
    allocation_kw: dict[str, float]  # the step to APPLY now (k = 0)
    plan_kw: dict[str, list[float]]  # whole plan, k = 0 .. horizon-1
    grid_kw: list[float]
    solar_kw: list[float]
    shortfall_conservative_kwh: dict[str, float]  # u
    shortfall_nominal_kwh: dict[str, float]  # v
    fairness_z: float
    peak_grid_kw: float
    objective: float
    solve_ms: float


def solve_lp(
    states: Sequence[EVState],
    deadlines: Mapping[str, DeadlineSteps],
    k_now: int,
    grid_max_kw: float,
    solar_kw: float,
    dt_h: float,
    weights: LPWeights = DEFAULT_WEIGHTS,
    solver: str = "auto",
) -> LPResult:
    """Build and solve the LP from step k_now; deadlines are absolute step indices."""
    needy = [s for s in states if s.energy_required_kwh() > ENERGY_TOL_KWH]
    rel: dict[str, tuple[int, int, int]] = {}
    for s in needy:
        d = deadlines[s.spec.ev_id]
        tau, nu, h = d.tau - k_now, d.nu - k_now, d.horizon - k_now
        if not 1 <= tau <= nu <= h:
            raise LPError(f"{s.spec.ev_id}: deadlines must satisfy 1 <= tau <= nu <= H, got {d}")
        rel[s.spec.ev_id] = (tau, nu, h)
    horizon = max((r[2] for r in rel.values()), default=1)

    prob = pulp.LpProblem("gridwise_step", pulp.LpMinimize)
    P = {
        (s.spec.ev_id, k): prob.add_variable(f"P_{i}_{k}", 0, s.spec.max_power_kw)
        for i, s in enumerate(needy)
        for k in range(rel[s.spec.ev_id][2])
    }
    Pg = [prob.add_variable(f"Pg_{k}", 0, grid_max_kw) for k in range(horizon)]
    Ps = [prob.add_variable(f"Ps_{k}", 0, solar_kw) for k in range(horizon)]
    u = {s.spec.ev_id: prob.add_variable(f"u_{i}", 0) for i, s in enumerate(needy)}
    v = {s.spec.ev_id: prob.add_variable(f"v_{i}", 0) for i, s in enumerate(needy)}
    z = prob.add_variable("z", 0)
    G = prob.add_variable("G", 0)

    prob.setObjective(
        weights.conservative * pulp.lpSum(u.values())
        + weights.nominal * pulp.lpSum(v.values())
        + weights.fairness * z
        + weights.grid_energy * dt_h * pulp.lpSum(Pg)
        + weights.peak * G
        + weights.early * pulp.lpSum(k * var for (_, k), var in P.items())
    )
    if weights.urgency > 0:  # added only when on, so the default LP is unchanged
        prob.setObjective(
            prob.objective
            + weights.urgency * pulp.lpSum(k / rel[ev][0] * var for (ev, k), var in P.items())
        )
    for k in range(horizon):  # E2 power balance, O5 peak
        prob += (
            pulp.lpSum(var for (_, kk), var in P.items() if kk == k) == Pg[k] + Ps[k],
            f"bal_{k}",
        )
        prob += (Pg[k] <= G, f"peak_{k}")
    for i, s in enumerate(needy):
        ev, (tau, nu, h) = s.spec.ev_id, rel[s.spec.ev_id]
        e_req, gain = s.energy_required_kwh(), s.spec.efficiency * dt_h
        prob += (gain * pulp.lpSum(P[ev, k] for k in range(tau)) + u[ev] >= e_req, f"O1_{i}")
        prob += (gain * pulp.lpSum(P[ev, k] for k in range(nu)) + v[ev] >= e_req, f"O2_{i}")
        prob += (gain * pulp.lpSum(P[ev, k] for k in range(h)) <= e_req, f"O3_{i}")
        prob += (u[ev] <= e_req * z, f"O4_{i}")

    start = time.perf_counter()
    stats = prob.solve(make_solver(solver))
    solve_ms = 1000 * (time.perf_counter() - start)
    if stats.status != pulp.constants.LpSolveStatus.Optimal:
        raise LPError(f"solver status: {stats.status_str}")

    plan = {s.spec.ev_id: [0.0] * horizon for s in states}
    for (ev, k), var in P.items():
        plan[ev][k] = var.value() or 0.0
    allocation = {}
    for s in states:  # clean solver round-off on the step we apply; never hide a real error
        raw, cap = plan[s.spec.ev_id][0], request_kw(s, dt_h)
        if raw < -CLEANUP_TOL_KW or raw > cap + CLEANUP_TOL_KW:
            raise LPError(f"{s.spec.ev_id}: solver returned {raw:.6f} kW, limit {cap:.6f} kW")
        allocation[s.spec.ev_id] = min(max(raw, 0.0), cap)

    return LPResult(
        status=stats.status_str,
        allocation_kw=allocation,
        plan_kw=plan,
        grid_kw=[g.value() or 0.0 for g in Pg],
        solar_kw=[x.value() or 0.0 for x in Ps],
        shortfall_conservative_kwh={ev: var.value() or 0.0 for ev, var in u.items()},
        shortfall_nominal_kwh={ev: var.value() or 0.0 for ev, var in v.items()},
        fairness_z=z.value() or 0.0,
        peak_grid_kw=G.value() or 0.0,
        objective=pulp.value(prob.objective) or 0.0,
        solve_ms=solve_ms,
    )
