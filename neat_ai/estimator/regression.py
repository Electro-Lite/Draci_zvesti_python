"""The per-card strength model: p(A beats B) = sigmoid(sum of strength per card x (copies in A - copies in B)).

Antisymmetric by construction, so p(A, B) + p(B, A) = 1.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from neat_ai.estimator.data import deck_array


class CardStrength:
    def __init__(self, strengths, vocabulary=()):
        self.strengths, self.vocabulary = np.asarray(strengths, dtype=float), list(vocabulary)

    def predict_arrays(self, deck_a, deck_b):
        return 1 / (1 + np.exp(-(deck_a - deck_b) @ self.strengths))

    def win_probability_for_cards(self, card_ids_a, card_ids_b) -> float:
        """Chance that deck A beats deck B, for decks given as lists of card ids."""
        deck_a, deck_b = deck_array(card_ids_a, self.vocabulary), deck_array(card_ids_b, self.vocabulary)
        if deck_a is None or deck_b is None:
            raise ValueError("A deck uses a card that is not in the model's vocabulary")
        return float(self.predict_arrays(deck_a, deck_b))

    def save(self, directory) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        data = {"vocabulary": self.vocabulary, "strengths": self.strengths.tolist()}
        (directory / "strengths.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    @classmethod
    def load(cls, directory) -> "CardStrength":
        data = json.loads((Path(directory) / "strengths.json").read_text(encoding="utf-8"))
        return cls(data["strengths"], data["vocabulary"])


def fit_card_strength(train, vocabulary=(), epochs=400, rate=1.0, l2=1e-3) -> CardStrength:
    """Weighted logistic regression by gradient descent; a pair counts as much as the games behind it."""
    difference = (train.deck_a - train.deck_b).astype(float)
    weights = train.games / train.games.sum()
    strengths = np.zeros(difference.shape[1])
    for _ in range(epochs):
        p = 1 / (1 + np.exp(-difference @ strengths))
        gradient = difference.T @ (weights * (p - train.target)) + l2 * strengths
        strengths -= rate * gradient
    return CardStrength(strengths, vocabulary)
