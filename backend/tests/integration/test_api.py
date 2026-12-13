"""Phase 8 API: every streamed number must come from the real engine run."""

import pytest
from fastapi.testclient import TestClient

from app.electrical.constraints import StepLimits
from app.experiments import SOLAR_KW
from app.main import app
from app.optimization.baselines import earliest_deadline_first
from app.simulation.engine import run_simulation
from app.simulation.random_scenarios import random_scenario

client = TestClient(app)


def test_methods_lists_the_default():
    body = client.get("/api/methods").json()
    assert body["default"] == "LP-U+u2.0" and body["default"] in body["methods"]


def test_edf_run_matches_a_direct_engine_run():
    body = client.get("/api/run", params={"method": "B3-EDF", "sigma": 0.2, "seed": 3}).json()
    sc = random_scenario(3, 0.2)
    direct = run_simulation(
        sc.specs, earliest_deadline_first, "B3-EDF", StepLimits(20.0, SOLAR_KW),
        departures_h=sc.actual_departure_h,
    )  # fmt: skip
    assert body["metrics"]["unmet_kwh"] == pytest.approx(direct.metrics["unmet_kwh"], abs=1e-3)
    assert len(body["frames"]) == len(direct.steps)
    assert body["meta"]["agent_log"] is False and body["prediction"] is None
    last_soc = {}
    for f in body["frames"]:  # power balance holds and SoC never goes down
        total = sum(c["power_kw"] for c in f["cars"].values())
        assert total == pytest.approx(f["grid_kw"] + f["solar_kw"], abs=1e-3)
        assert f["grid_kw"] <= 20.0 + 1e-6
        for ev, c in f["cars"].items():
            assert c["soc_pct"] >= last_soc.get(ev, 0.0) - 1e-6
            last_soc[ev] = c["soc_pct"]


def test_agent_run_has_intervals_and_a_real_log():
    body = client.get("/api/run", params={"sigma": 0.2, "seed": 3}).json()
    assert body["meta"]["method"] == "LP-U+u2.0" and body["meta"]["agent_log"] is True
    for est in body["prediction"].values():
        assert est["lower_h"] <= est["point_h"] <= est["upper_h"]
    entries = [e for f in body["frames"] for e in f["log"]]
    assert any(e["agent"] == "Grid Guardian" for e in entries)
    assert all(e["k"] == f["k"] for f in body["frames"] for e in f["log"])


def test_bad_requests_are_rejected():
    assert client.get("/api/run", params={"method": "magic"}).status_code == 422
    assert client.get("/api/run", params={"sigma": 5}).status_code == 422


def test_websocket_streams_every_frame_then_done():
    rest = client.get("/api/run", params={"method": "B3-EDF", "sigma": 0.2, "seed": 1}).json()
    with client.websocket_connect("/ws/run") as ws:
        ws.send_json({"method": "B3-EDF", "sigma": 0.2, "seed": 1, "steps_per_s": 1000})
        assert ws.receive_json()["type"] == "meta"
        frames = []
        while (msg := ws.receive_json())["type"] == "frame":
            frames.append(msg)
        assert msg["type"] == "done"
    assert len(frames) == len(rest["frames"])
    assert msg["metrics"] == rest["metrics"]


def test_websocket_reports_a_bad_request():
    with client.websocket_connect("/ws/run") as ws:
        ws.send_json({"method": "magic"})
        assert ws.receive_json()["type"] == "error"
