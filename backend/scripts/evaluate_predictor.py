"""RQ1: Random Forest vs declared departure time on the synthetic dataset.

Usage (from backend/):  python -m scripts.evaluate_predictor
SYNTHETIC data, sigma_train = sigma_test = 0.2. Errors in minutes.
"""

from app.prediction.dataset import TARGET, make_splits
from app.prediction.model import DeclaredBaseline, RFDeparturePredictor, mae, rmse

SEED = 2026


def main() -> None:
    splits = make_splits(5_000, 2_000, 2_000, 0.2, 0.2, SEED)
    train, test = splits["train"], splits["test"]
    models = [DeclaredBaseline().fit(train), RFDeparturePredictor(seed=SEED).fit(train)]

    print("\nRQ1 · test set, 2000 sessions (SYNTHETIC, sigma = 0.2)")
    print(f"{'group':<12}{'predictor':<16}{'MAE min':>10}{'RMSE min':>10}")
    groups = [("all", test)] + list(test.groupby("driver_type"))
    for label, df in groups:
        for m in models:
            pred = m.predict(df)
            print(
                f"{label:<12}{m.name:<16}{60 * mae(df[TARGET], pred):>10.1f}"
                f"{60 * rmse(df[TARGET], pred):>10.1f}"
            )
    print("\nPermutation importance on the test set (rise in MAE of log-ratio)")
    for name, value in models[1].feature_importances(test).items():
        print(f"  {name:<18}{value:.4f}")


if __name__ == "__main__":
    main()
