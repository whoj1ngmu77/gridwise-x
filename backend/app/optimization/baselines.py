"""Baseline schedulers B1-B3 (spec v0.2, section 9).

Each baseline decides ONE step at a time, using only information the real
system would have: current EV states, declared departures, and the facility
capacity for this step. They are deliberately simple so the LP has an honest
yardstick.

Common rule: an EV never requests more than it can usefully absorb this step,
    request_i = min(P̄_i, E_req_i / (η_i · Δt))
so no baseline can overcharge a battery.
"""

from collections.abc import Callable, Sequence

from app.electrical.battery import EVState

# A scheduler gets the EVs that can charge now, the facility capacity (kW), the step
# length (h) and the current step index k, and returns kW per EV for this step.
Scheduler = Callable[[Sequence[EVState], float, float, int], dict[str, float]]


def request_kw(state: EVState, dt_h: float) -> float:
    """Most power (facility-side) this EV can usefully take in one step."""
    needed_kw = state.energy_required_kwh() / (state.spec.efficiency * dt_h)
    return min(state.spec.max_power_kw, needed_kw)


def uncontrolled(
    active: Sequence[EVState], capacity_kw: float, dt_h: float, k: int = 0
) -> dict[str, float]:
    """B1: every EV draws its request; if the total exceeds capacity, all are
    scaled down by the same factor (like a facility-level current limit)."""
    requests = {s.spec.ev_id: request_kw(s, dt_h) for s in active}
    total_kw = sum(requests.values())
    scale = 1.0 if total_kw <= capacity_kw else capacity_kw / total_kw
    return {ev_id: p * scale for ev_id, p in requests.items()}


def equal_share(
    active: Sequence[EVState], capacity_kw: float, dt_h: float, k: int = 0
) -> dict[str, float]:
    """B2: split capacity equally; power an EV cannot use is redistributed
    to the others (water-filling)."""
    requests = sorted((request_kw(s, dt_h), s.spec.ev_id) for s in active)
    alloc: dict[str, float] = {}
    remaining_kw = capacity_kw
    for i, (req_kw, ev_id) in enumerate(requests):
        share_kw = remaining_kw / (len(requests) - i)
        alloc[ev_id] = min(req_kw, share_kw)
        remaining_kw -= alloc[ev_id]
    return alloc


def earliest_deadline_first(
    active: Sequence[EVState], capacity_kw: float, dt_h: float, k: int = 0
) -> dict[str, float]:
    """B3: serve EVs in order of DECLARED departure (ties by id), each up to
    its request, until capacity runs out."""
    order = sorted(active, key=lambda s: (s.spec.declared_departure_h, s.spec.ev_id))
    alloc: dict[str, float] = {}
    remaining_kw = capacity_kw
    for state in order:
        alloc[state.spec.ev_id] = min(request_kw(state, dt_h), remaining_kw)
        remaining_kw -= alloc[state.spec.ev_id]
    return alloc


BASELINES: dict[str, Scheduler] = {
    "B1-uncontrolled": uncontrolled,
    "B2-equal-share": equal_share,
    "B3-EDF": earliest_deadline_first,
}
