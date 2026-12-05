"""Evaluation metrics (spec v0.2, section 9)."""

from collections.abc import Sequence


def jain_index(values: Sequence[float]) -> float:
    """Jain's fairness index J = (Σx)² / (n·Σx²), in [1/n, 1]; 1 = perfectly equal.

    By convention J = 1 when every value is zero (nobody favoured).
    """
    n = len(values)
    if n == 0:
        raise ValueError("jain_index needs at least one value")
    sum_sq = sum(x * x for x in values)
    if sum_sq == 0:
        return 1.0
    return sum(values) ** 2 / (n * sum_sq)
