"""Random evaluation scenarios for Phase 6 (spec v0.2, section 9).

SYNTHETIC. Each scenario: 5 EVs (one per bay: 3 AC 22 kW + 2 DC 50 kW) arriving
at random times in the first hour. Driver behaviour comes from the documented
session generator, so each EV also has the arrival-time features (clock hour,
weekday) the Prediction Agent uses, and a hidden actual departure.

Assumptions: battery 40-80 kWh, initial SoC 10-60 %, requested energy from the
session (capped by the battery); bays assigned once, by A5's ranking on
battery-side average power over the declared stay (top 2 -> DC). No queueing.
"""

import math
from dataclasses import dataclass

import numpy as np

from app.electrical.battery import CHARGER_EFFICIENCY, CHARGER_RATING_KW, ChargerType, EVSpec
from app.prediction.dataset import generate_sessions
from app.simulation.timegrid import DT_H

N_EVS = 5
N_DC = 2


@dataclass(frozen=True)
class Scenario:
    seed: int
    sigma: float
    specs: list[EVSpec]
    actual_departure_h: dict[str, float]  # simulator only: never given to agents
    context: dict[str, tuple[float, int]]  # ev_id -> (clock arrival hour, weekday)


def random_scenario(seed: int, sigma: float) -> Scenario:
    rng = np.random.default_rng(seed)
    sessions = generate_sessions(N_EVS, sigma, seed + 5_000_000)
    arrivals_h = sorted(math.ceil(rng.uniform(0, 1.0) / DT_H) * DT_H for _ in range(N_EVS))

    drafts = []
    for i, (row, arrival_h) in enumerate(zip(sessions.itertuples(), arrivals_h, strict=True)):
        capacity = float(round(rng.uniform(40, 80)))
        soc0 = float(round(rng.uniform(10, 60)))
        energy = min(row.energy_kwh, capacity * (100 - soc0) / 100)
        target = min(100.0, round(soc0 + max(energy, 0.02 * capacity) / capacity * 100, 1))
        drafts.append(
            {
                "ev_id": f"EV-{i + 1}",
                "capacity_kwh": capacity,
                "initial_soc_pct": soc0,
                "target_soc_pct": target,
                "arrival_h": arrival_h,
                "declared_departure_h": arrival_h + row.declared_stay_h,
                "actual_h": arrival_h + row.actual_stay_h,
                "context": (row.arrival_h, int(row.weekday)),
                "avg_kw": capacity * (target - soc0) / 100 / row.declared_stay_h,
            }
        )

    ranked = sorted(drafts, key=lambda d: (-d["avg_kw"], d["declared_departure_h"], d["ev_id"]))
    dc_ids = {d["ev_id"] for d in ranked[:N_DC]}
    specs = []
    for d in drafts:
        charger = ChargerType.DC if d["ev_id"] in dc_ids else ChargerType.AC
        specs.append(
            EVSpec(
                ev_id=d["ev_id"],
                capacity_kwh=d["capacity_kwh"],
                initial_soc_pct=d["initial_soc_pct"],
                target_soc_pct=d["target_soc_pct"],
                charger_type=charger,
                charger_rating_kw=CHARGER_RATING_KW[charger],
                efficiency=CHARGER_EFFICIENCY[charger],
                arrival_h=d["arrival_h"],
                declared_departure_h=d["declared_departure_h"],
            )
        )
    return Scenario(
        seed=seed,
        sigma=sigma,
        specs=specs,
        actual_departure_h={d["ev_id"]: d["actual_h"] for d in drafts},
        context={d["ev_id"]: d["context"] for d in drafts},
    )
