"""Experiment runner: complete paired rows, resumable without duplicates."""

import csv

from app.experiments import METHODS, run_experiment


def test_small_run_writes_paired_rows_and_resumes(tmp_path):
    out = tmp_path / "results.csv"
    run_experiment(out, [20.0], [0.2], range(2), solver="cbc", progress=lambda _: None)
    rows = list(csv.DictReader(out.open()))
    assert len(rows) == 2 * len(METHODS)
    assert {r["method"] for r in rows} == set(METHODS)

    run_experiment(out, [20.0], [0.2], range(3), solver="cbc", progress=lambda _: None)
    rows = list(csv.DictReader(out.open()))
    assert len(rows) == 3 * len(METHODS)  # seeds 0-1 skipped, only seed 2 added
    lp_rows = [r for r in rows if r["method"].startswith("LP")]
    assert all(r["solver"] == "cbc" and int(r["fallbacks"]) == 0 for r in lp_rows)

    by_seed = {}
    for r in rows:
        by_seed.setdefault(r["seed"], {})[r["method"]] = float(r["unmet_kwh"])
    for methods in by_seed.values():  # the oracle is never worse than EDF
        assert methods["LP-O"] <= methods["B3-EDF"] + 1e-5
