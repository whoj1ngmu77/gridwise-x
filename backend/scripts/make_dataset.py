"""Write the documented synthetic dataset to data/synthetic/ (repo root).

Usage (from backend/):  python -m scripts.make_dataset
"""

from pathlib import Path

from app.prediction.dataset import make_splits

OUT_DIR = Path(__file__).resolve().parents[2] / "data" / "synthetic"
SIGMA_TRAIN = 0.2  # spec v0.2 decision
SEED = 2026


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    splits = make_splits(5_000, 2_000, 2_000, SIGMA_TRAIN, SIGMA_TRAIN, SEED)
    for name, df in splits.items():
        path = OUT_DIR / f"sessions_{name}.csv"
        df.to_csv(path, index=False, float_format="%.4f")
        print(f"{path.name}: {len(df)} rows")


if __name__ == "__main__":
    main()
