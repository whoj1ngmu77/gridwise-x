"""EV Agent: reports one car's charging state. It never decides power."""

from app.agents.messages import EVStatus
from app.electrical.battery import EVState
from app.simulation.timegrid import DT_H, laxity_h


class EVAgent:
    def __init__(self, state: EVState):
        self.state = state

    def status(self, conservative_deadline_step: int, k: int, dt_h: float = DT_H) -> EVStatus:
        s = self.state
        return EVStatus(
            ev_id=s.spec.ev_id,
            soc_pct=s.soc_pct,
            energy_required_kwh=s.energy_required_kwh(),
            max_power_kw=s.spec.max_power_kw,
            efficiency=s.spec.efficiency,
            laxity_min=60 * laxity_h(s, conservative_deadline_step, k, dt_h),
        )
