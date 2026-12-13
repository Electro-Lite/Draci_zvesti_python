"""How good predicted win probabilities are, weighted by the number of games behind each pair."""

from __future__ import annotations

import numpy as np


def weighted_log_loss(predicted, dataset) -> float:
    p = np.clip(predicted, 1e-6, 1 - 1e-6)
    t = dataset.target
    loss = -(t * np.log(p) + (1 - t) * np.log(1 - p))
    return float(np.average(loss, weights=dataset.games))


def weighted_mae(predicted, dataset) -> float:
    return float(np.average(np.abs(predicted - dataset.target), weights=dataset.games))


def winner_accuracy(predicted, dataset) -> float:
    """How often the favoured deck is the one that won more games (pairs that ended level are ignored)."""
    counted = (dataset.target != 0.5) & (predicted != 0.5)  # a model that never picks a favourite has no accuracy
    if not counted.any():
        return float("nan")
    return float(np.mean((predicted[counted] > 0.5) == (dataset.target[counted] > 0.5)))


def _percent(value) -> str:
    return "n/a" if value != value else f"{value:.1%}"


def report(name, predicted, dataset) -> str:
    return (
        f"{name:28} log-loss {weighted_log_loss(predicted, dataset):.4f}   "
        f"MAE {weighted_mae(predicted, dataset):.4f}   winner right {_percent(winner_accuracy(predicted, dataset))}"
    )
