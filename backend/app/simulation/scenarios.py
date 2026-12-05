"""Reference demonstration scenario (spec v0.2, section A11).

Illustrative inputs for testing and demos: NOT measured data or results.
All EVs arrive at t = 0 h. Charger assignment follows A5 (EV-1, EV-2 on DC).
"""

from app.electrical.battery import CHARGER_EFFICIENCY, CHARGER_RATING_KW, ChargerType, EVSpec

# ev_id, capacity_kwh, initial_soc_pct, target_soc_pct, charger, declared_departure_h
_REFERENCE_EVS = [
    ("EV-1", 60, 20, 80, ChargerType.DC, 1.0),
    ("EV-2", 50, 40, 90, ChargerType.DC, 2.0),
    ("EV-3", 75, 30, 80, ChargerType.AC, 3.0),
    ("EV-4", 40, 60, 90, ChargerType.AC, 1.5),
    ("EV-5", 60, 50, 100, ChargerType.AC, 4.0),
]


def reference_ev_specs() -> list[EVSpec]:
    """Return the five reference EVs as validated EVSpec objects."""
    return [
        EVSpec(
            ev_id=ev_id,
            capacity_kwh=capacity,
            initial_soc_pct=soc0,
            target_soc_pct=target,
            charger_type=charger,
            charger_rating_kw=CHARGER_RATING_KW[charger],
            efficiency=CHARGER_EFFICIENCY[charger],
            arrival_h=0.0,
            declared_departure_h=departure,
        )
        for ev_id, capacity, soc0, target, charger, departure in _REFERENCE_EVS
    ]
