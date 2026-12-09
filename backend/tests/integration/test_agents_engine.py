"""The Coordinator and its agents running inside the engine."""

from app.agents import coordinator as coordinator_module
from app.agents.coordinator import Coordinator
from app.agents.grid_guardian import GridGuardian
from app.agents.prediction_agent import PredictionAgent
from app.agents.renewable_agent import RenewableAgent
from app.electrical.constraints import StepLimits
from app.optimization.lp import LPError
from app.prediction.conformal import SplitConformal
from app.prediction.dataset import generate_sessions
from app.prediction.model import DeclaredBaseline
from app.simulation.departures import reference_actual_departures
from app.simulation.engine import run_simulation
from app.simulation.scenarios import reference_ev_specs

LIMITS = StepLimits(grid_max_kw=50.0, solar_available_kw=15.0)
SPECS = reference_ev_specs()


def make_coordinator() -> Coordinator:
    cp = SplitConformal(DeclaredBaseline(), 0.1, "log").calibrate(generate_sessions(1_000, 0.2, 3))
    return Coordinator(PredictionAgent(cp), RenewableAgent(lambda k: 15.0), GridGuardian(50.0))


def test_coordinator_runs_reference_scenario_cleanly():
    c = make_coordinator()
    r = run_simulation(SPECS, c, "agents", LIMITS)
    assert r.metrics["ev_met_pct"] == 100.0
    assert c.fallbacks == 0
    approvals = [e for e in c.log if e.agent == "Grid Guardian"]
    assert all(e.text.startswith("approved") for e in approvals)
    assert len({e.k for e in approvals}) == len(approvals)  # one verdict per decided step


def test_ev1_risk_is_flagged_from_real_values():
    c = make_coordinator()
    run_simulation(SPECS, c, "agents", LIMITS)
    first = [e for e in c.log if e.k == 0 and e.agent == "EV"]
    assert first and first[0].text.startswith("EV-1 cannot finish")


def test_lp_failure_falls_back_to_edf_and_is_logged(monkeypatch):
    def broken(*args, **kwargs):
        raise LPError("simulated solver failure")

    monkeypatch.setattr(coordinator_module, "solve_lp", broken)
    c = make_coordinator()
    r = run_simulation(SPECS, c, "agents", LIMITS)
    assert c.fallbacks > 0
    assert any(e.level == "critical" and "EDF fallback" in e.text for e in c.log)
    assert r.metrics["ev_met_pct"] == 100.0  # EDF alone meets every target at sigma 0


def test_estimates_do_not_depend_on_actual_departures():
    c1, c2 = make_coordinator(), make_coordinator()
    run_simulation(SPECS, c1, "a", LIMITS, departures_h=reference_actual_departures(SPECS, 0.3, 1))
    run_simulation(SPECS, c2, "b", LIMITS, departures_h=reference_actual_departures(SPECS, 0.3, 2))
    for s in SPECS:
        assert c1.prediction.estimate(s) == c2.prediction.estimate(s)
