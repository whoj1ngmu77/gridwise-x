"""Coordinator Agent: runs one decision cycle per step and plugs into the engine.

Cycle (spec v0.2, sections 6-7):
  1. Prediction Agent -> a departure interval per car (made once, at arrival)
  2. deadlines from the interval, promotion ladder if a deadline has passed
  3. EV Agents -> status incl. laxity; Renewable Agent -> solar available
  4. solve the LP;  5. Grid Guardian validates the step
  6. on solver failure or rejection: EDF fallback, re-validated, logged
Every log line is built from these values, never pre-written.
"""

from collections.abc import Sequence

from app.agents.ev_agent import EVAgent
from app.agents.grid_guardian import GridGuardian
from app.agents.messages import LogEntry
from app.agents.prediction_agent import PredictionAgent
from app.agents.renewable_agent import RenewableAgent
from app.electrical.battery import EVState
from app.optimization.baselines import earliest_deadline_first
from app.optimization.lp import DEFAULT_WEIGHTS, LPError, LPWeights, solve_lp
from app.simulation.timegrid import deadlines_from_interval, promote_deadlines


class Coordinator:
    def __init__(
        self,
        prediction: PredictionAgent,
        renewable: RenewableAgent,
        guardian: GridGuardian,
        weights: LPWeights = DEFAULT_WEIGHTS,
    ):
        self.prediction = prediction
        self.renewable = renewable
        self.guardian = guardian
        self.weights = weights
        self.solver = "auto"  # pin "cbc" or "highs" for reproducible experiments
        self.log: list[LogEntry] = []
        self.fallbacks = 0
        self.solve_ms: list[float] = []

    def _say(self, k: int, agent: str, text: str, level: str = "info") -> None:
        self.log.append(LogEntry(k=k, agent=agent, level=level, text=text))

    def __call__(
        self, active: Sequence[EVState], capacity_kw: float, dt_h: float, k: int
    ) -> dict[str, float]:
        solar = self.renewable.report(k)
        specs = {s.spec.ev_id: s.spec for s in active}
        deadlines = {}
        for s in active:
            ev_id = s.spec.ev_id
            est = self.prediction.estimate(s.spec)
            d = deadlines_from_interval(est.lower_h, est.point_h, est.upper_h, dt_h)
            d, promoted = promote_deadlines(d, k)
            if promoted:
                steps = ", ".join(promoted)
                self._say(k, "Prediction", f"{ev_id} still parked past its estimate: {steps}")
            deadlines[ev_id] = d
            st = EVAgent(s).status(d.tau, k, dt_h)
            if st.laxity_min < 0 and st.energy_required_kwh > 1e-6:
                self._say(
                    k,
                    "EV",
                    f"{ev_id} cannot finish by its conservative deadline: laxity "
                    f"{st.laxity_min:.1f} min, {st.energy_required_kwh:.2f} kWh still needed",
                    "warning",
                )

        try:
            r = solve_lp(
                active,
                deadlines,
                k,
                self.guardian.grid_max_kw,
                solar.available_kw,
                dt_h,
                self.weights,
                self.solver,
            )
            allocation = r.allocation_kw
            self.solve_ms.append(r.solve_ms)
            charging = ", ".join(f"{ev} {p:.1f} kW" for ev, p in allocation.items() if p > 0.05)
            self._say(
                k,
                "Coordinator",
                f"LP {r.status} in {r.solve_ms:.0f} ms: {charging or 'no charging'}; "
                f"grid {r.grid_kw[0]:.1f} kW, solar {r.solar_kw[0]:.1f} of "
                f"{solar.available_kw:.1f} kW",
            )
        except LPError as err:
            allocation = self._fallback(k, active, capacity_kw, dt_h, f"LP failed ({err})")

        verdict = self.guardian.validate(allocation, specs, solar.available_kw)
        if verdict.approved:
            self._say(k, "Grid Guardian", "approved: E1-E4 satisfied")
        else:
            reasons = "; ".join(v.message for v in verdict.violations)
            self._say(k, "Grid Guardian", f"rejected: {reasons}", "critical")
            allocation = self._fallback(k, active, capacity_kw, dt_h, "Guardian rejection")
        return allocation

    def _fallback(
        self, k: int, active: Sequence[EVState], capacity_kw: float, dt_h: float, why: str
    ) -> dict[str, float]:
        self.fallbacks += 1
        self._say(k, "Coordinator", f"{why}: using EDF fallback for this step", "critical")
        return earliest_deadline_first(active, capacity_kw, dt_h, k)
