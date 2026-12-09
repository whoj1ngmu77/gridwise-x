"""Plan C runner: every variant runs on the same scenario, default LP unchanged."""

import csv

from app.experiments import run_experiment
from app.extension import VARIANTS, eval_schedulers, tuning_schedulers


def test_tuning_and_eval_write_paired_rows(tmp_path):
    out = tmp_path / "tune.csv"
    run_experiment(out, [20.0], [0.2], range(1), "cbc", lambda _: None, tuning_schedulers)
    rows = list(csv.DictReader(out.open()))
    assert {r["method"] for r in rows} == {"B3-EDF", *VARIANTS}
    assert all(int(r["fallbacks"]) == 0 for r in rows)

    out2 = tmp_path / "eval.csv"
    run_experiment(out2, [20.0], [0.2], range(1), "cbc", lambda _: None,
                   eval_schedulers("LP-U+u0.5"))  # fmt: skip
    rows2 = list(csv.DictReader(out2.open()))
    assert [r["method"] for r in rows2] == ["B3-EDF", "LP-U", "LP-U+u0.5"]
    lpu = {r["method"]: r["unmet_kwh"] for r in rows if r["method"] == "LP-U"}
    assert lpu["LP-U"] == next(r["unmet_kwh"] for r in rows2 if r["method"] == "LP-U")
