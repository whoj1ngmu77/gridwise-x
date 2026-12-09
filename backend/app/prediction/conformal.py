"""Split-conformal prediction intervals (spec v0.2, section A7).

Recipe (alpha = 0.1 for a 90 % target):
  1. Fit the predictor on the TRAIN set only.
  2. On a separate CALIBRATION set, score every session by how wrong it was.
  3. q = the k-th smallest score, k = ceil((n + 1)(1 - alpha)).
  4. Interval for a new car = every value whose score would be <= q.

Two score scales:
  "log": s = |ln(y / y_hat)|  ->  [y_hat * e^-q, y_hat * e^+q]  (width grows with the stay)
  "abs": s = |y - y_hat|      ->  [y_hat - q,     y_hat + q]    (same width for every car)
Either way, if calibration and test sessions are exchangeable, at least 1 - alpha
of test sessions fall inside on average. Not guaranteed for each driver type.
"""

import math
from typing import Literal, Protocol

import numpy as np
import pandas as pd

from app.prediction.dataset import TARGET

Scale = Literal["log", "abs"]
MIN_STAY_H = 5 / 60  # no interval reaches below one 5-minute step


class Predictor(Protocol):
    def predict(self, df: pd.DataFrame) -> np.ndarray: ...


def conformal_quantile(scores: np.ndarray, alpha: float) -> float:
    """k-th smallest score with k = ceil((n + 1)(1 - alpha)); +inf if k > n."""
    if not 0 < alpha < 1:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    n = len(scores)
    k = math.ceil((n + 1) * (1 - alpha))
    if k > n:
        return math.inf  # too few calibration points for this alpha
    return float(np.sort(scores)[k - 1])


class SplitConformal:
    def __init__(self, predictor: Predictor, alpha: float = 0.1, scale: Scale = "log"):
        if scale not in ("log", "abs"):
            raise ValueError(f"scale must be 'log' or 'abs', got {scale}")
        self.predictor = predictor
        self.alpha = alpha
        self.scale = scale
        self.q: float | None = None
        self.n_calib = 0

    def _scores(self, y: np.ndarray, y_hat: np.ndarray) -> np.ndarray:
        if self.scale == "log":
            return np.abs(np.log(y / y_hat))
        return np.abs(y - y_hat)

    def calibrate(self, calib: pd.DataFrame) -> "SplitConformal":
        y = calib[TARGET].to_numpy(dtype=float)
        scores = self._scores(y, self.predictor.predict(calib))
        self.q = conformal_quantile(scores, self.alpha)
        self.n_calib = len(calib)
        return self

    def predict_interval(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return (lower, point, upper) stay durations in hours."""
        if self.q is None:
            raise RuntimeError("call calibrate() before predict_interval()")
        point = self.predictor.predict(df)
        if self.scale == "log":
            lower, upper = point * math.exp(-self.q), point * math.exp(self.q)
        else:
            lower, upper = point - self.q, point + self.q
        return np.maximum(lower, MIN_STAY_H), point, upper


def picp(y: np.ndarray, lower: np.ndarray, upper: np.ndarray) -> float:
    """Prediction Interval Coverage Probability: share of y inside [lower, upper]."""
    y = np.asarray(y)
    return float(np.mean((y >= lower) & (y <= upper)))


def mpiw(lower: np.ndarray, upper: np.ndarray) -> float:
    """Mean Prediction Interval Width (same unit as the inputs)."""
    return float(np.mean(np.asarray(upper) - np.asarray(lower)))
