"""Departure-duration predictors for RQ1 (spec v0.2, section A7).

Two predictors with the same interface:
* DeclaredBaseline  - trusts the driver: predicted stay = declared stay.
* RFDeparturePredictor - Random Forest on the arrival-time FEATURES.

The forest learns the LOG-RATIO  r = ln(actual / declared), not the stay in
hours. Driver noise is multiplicative (spec A6), so a 4 h stay and a 1 h stay
share one scale-free target; the stay is recovered as declared * exp(r_hat).
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance

from app.prediction.dataset import FEATURES, TARGET


def mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(np.asarray(y_true) - np.asarray(y_pred))))


def rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((np.asarray(y_true) - np.asarray(y_pred)) ** 2)))


class DeclaredBaseline:
    """Predict exactly what the driver declared (RQ1 baseline)."""

    name = "declared"

    def fit(self, df: pd.DataFrame) -> "DeclaredBaseline":
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return df["declared_stay_h"].to_numpy(dtype=float)


class RFDeparturePredictor:
    """Random Forest predicting stay duration (hours) from arrival-time features."""

    name = "random_forest"

    def __init__(self, n_estimators: int = 200, min_samples_leaf: int = 20, seed: int = 0):
        self.model = RandomForestRegressor(
            n_estimators=n_estimators,
            min_samples_leaf=min_samples_leaf,
            random_state=seed,
            n_jobs=-1,
        )
        self._fitted = False

    def fit(self, df: pd.DataFrame) -> "RFDeparturePredictor":
        log_ratio = np.log(df[TARGET] / df["declared_stay_h"])
        self.model.fit(df[FEATURES], log_ratio)  # only FEATURES: no hidden columns
        self._fitted = True
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        if not self._fitted:
            raise RuntimeError("call fit() before predict()")
        log_ratio_hat = self.model.predict(df[FEATURES])
        return df["declared_stay_h"].to_numpy(dtype=float) * np.exp(log_ratio_hat)

    def feature_importances(self, df: pd.DataFrame, seed: int = 0) -> dict[str, float]:
        """Permutation importance on held-out data: the rise in error when one
        feature's column is shuffled. Unlike the forest's built-in (impurity)
        importance, it does not reward noisy features with many unique values."""
        if not self._fitted:
            raise RuntimeError("call fit() before feature_importances()")
        log_ratio = np.log(df[TARGET] / df["declared_stay_h"])
        result = permutation_importance(
            self.model,
            df[FEATURES],
            log_ratio,
            n_repeats=5,
            random_state=seed,
            scoring="neg_mean_absolute_error",
        )
        return dict(zip(FEATURES, result.importances_mean.tolist(), strict=True))
