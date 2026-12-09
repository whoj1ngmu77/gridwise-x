"""RQ2: conformal coverage and width as driver noise changes.

Usage (from backend/):  python -m scripts.coverage_sweep
SYNTHETIC data. Train + calibrate at sigma = 0.2, test at each sigma_test.
Target coverage 90 % (alpha = 0.1). Widths in minutes.
"""

from app.prediction.conformal import SplitConformal, mpiw, picp
from app.prediction.dataset import TARGET, generate_sessions, make_splits
from app.prediction.model import RFDeparturePredictor

SEED = 2026
SIGMAS_TEST = (0.0, 0.1, 0.2, 0.3, 0.4)


def main() -> None:
    s = make_splits(5_000, 2_000, 2_000, 0.2, 0.2, SEED)
    rf = RFDeparturePredictor(seed=SEED).fit(s["train"])
    cps = {scale: SplitConformal(rf, 0.1, scale).calibrate(s["calib"]) for scale in ("log", "abs")}

    print("\nRQ2 · coverage vs sigma_test (target 90 %, trained/calibrated at sigma 0.2)")
    print(f"{'sigma_test':<12}{'scale':<7}{'PICP %':>8}{'MPIW min':>10}")
    for sigma in SIGMAS_TEST:
        test = generate_sessions(2_000, sigma, SEED + 3_000_000 + int(sigma * 100))
        for scale, cp in cps.items():
            lo, _, hi = cp.predict_interval(test)
            print(
                f"{sigma:<12}{scale:<7}{100 * picp(test[TARGET], lo, hi):>8.1f}"
                f"{60 * mpiw(lo, hi):>10.1f}"
            )

    print("\nCoverage by driver type at sigma_test = 0.2 (guarantee is on average only)")
    print(f"{'type':<12}{'scale':<7}{'PICP %':>8}{'MPIW min':>10}")
    for dtype, df in s["test"].groupby("driver_type"):
        for scale, cp in cps.items():
            lo, _, hi = cp.predict_interval(df)
            print(
                f"{dtype:<12}{scale:<7}{100 * picp(df[TARGET], lo, hi):>8.1f}"
                f"{60 * mpiw(lo, hi):>10.1f}"
            )


if __name__ == "__main__":
    main()
