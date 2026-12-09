"""Agent tests: each agent alone, with hand-checked values."""

import inspect
import math

import pytest
from pydantic import ValidationError

from app.agents.ev_agent import EVAgent
from app.agents.grid_guardian import GridGuardian
from app.agents.messages import EVStatus
from app.agents.prediction_agent import PredictionAgent
from app.agents.renewable_agent import RenewableAgent
from app.electrical.battery import EVState
from app.prediction.conformal import SplitConformal
from app.prediction.dataset import generate_sessions
from app.prediction.model import DeclaredBaseline
from app.simulation.scenarios import reference_ev_specs

SPECS = {s.ev_id: s for s in reference_ev_specs()}


def test_messages_are_validated_and_frozen():
    with pytest.raises(ValidationError):
        EVStatus(
            ev_id="x",
            soc_pct=50,
            energy_required_kwh=-1,
            max_power_kw=22,
            efficiency=0.9,
            laxity_min=0,
        )
    msg = EVStatus(
        ev_id="x", soc_pct=50, energy_required_kwh=1, max_power_kw=22, efficiency=0.9, laxity_min=0
    )
    with pytest.raises(ValidationError):
        msg.soc_pct = 60


def test_ev_agent_reports_hand_derived_laxity():
    status = EVAgent(EVState.from_spec(SPECS["EV-1"])).status(conservative_deadline_step=9, k=0)
    assert status.laxity_min == pytest.approx(-1.4516, abs=1e-3)
    assert status.energy_required_kwh == pytest.approx(36.0)


def test_prediction_agent_falls_back_without_a_model():
    est = PredictionAgent(conformal=None).estimate(SPECS["EV-2"])  # declared stay 2 h
    assert est.fallback_used
    assert (est.lower_h, est.point_h, est.upper_h) == (1.0, 2.0, 3.0)


def test_prediction_agent_uses_calibrated_log_interval():
    cp = SplitConformal(DeclaredBaseline(), 0.1, "log").calibrate(
        generate_sessions(500, 0.2, seed=1)
    )
    agent = PredictionAgent(cp)
    est = agent.estimate(SPECS["EV-2"])
    assert not est.fallback_used and est.coverage_target == pytest.approx(0.9)
    assert est.lower_h == pytest.approx(2.0 * math.exp(-cp.q))
    assert est.upper_h == pytest.approx(2.0 * math.exp(cp.q))
    assert agent.estimate(SPECS["EV-2"]) is est  # made once, at arrival


def test_prediction_agent_cannot_see_actual_departures():
    """Leakage guard: the only input is the EVSpec, which holds no actual departure."""
    assert list(inspect.signature(PredictionAgent.estimate).parameters) == ["self", "spec"]
    assert not any("actual" in name for name in type(SPECS["EV-1"]).model_fields)


def test_renewable_agent_reports_profile():
    agent = RenewableAgent(lambda k: 15.0 if k < 12 else 5.0)
    assert agent.report(0).available_kw == 15.0
    assert agent.report(12).available_kw == 5.0


def test_guardian_approves_valid_and_rejects_invalid_steps():
    guardian = GridGuardian(grid_max_kw=50.0)
    ok = guardian.validate({"EV-1": 50.0, "EV-3": 15.0}, SPECS, solar_kw=15.0)
    bad = guardian.validate({"EV-3": 25.0}, SPECS, solar_kw=15.0)  # AC charger is 22 kW
    assert ok.approved and ok.violations == []
    assert not bad.approved and bad.violations[0].constraint == "E1"


def test_prediction_agent_uses_each_cars_own_calendar_context():
    seen = []

    class RecordingPredictor:
        def predict(self, df):
            seen.append((float(df["arrival_h"].iloc[0]), int(df["weekday"].iloc[0])))
            return df["declared_stay_h"].to_numpy(dtype=float)

    cp = SplitConformal(RecordingPredictor(), 0.1, "log")
    cp.calibrate(generate_sessions(100, 0.2, seed=2))
    seen.clear()
    agent = PredictionAgent(cp, context={"EV-1": (17.5, 6)})
    agent.estimate(SPECS["EV-1"])
    agent.estimate(SPECS["EV-2"])  # no context -> defaults
    assert seen == [(17.5, 6), (9.0, 2)]
