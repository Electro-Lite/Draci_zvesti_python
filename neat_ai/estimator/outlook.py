"""Both estimators together, for showing a win chance before a match.

    outlook = Outlook.load("trained_ai/estimator")   # folders "regression" and "neat"
    outlook.win_chances(card_ids_a, card_ids_b)      # {"regression": 0.58, "neat": 0.57}

Whichever model is not on disk is simply left out.
"""

from __future__ import annotations

from pathlib import Path

from neat_ai.estimator.estimator import NeatEstimator
from neat_ai.estimator.regression import CardStrength


class Outlook:
    def __init__(self, regression: CardStrength | None = None, neat: NeatEstimator | None = None):
        self.regression, self.neat = regression, neat

    @classmethod
    def load(cls, directory) -> "Outlook":
        directory = Path(directory)
        regression = CardStrength.load(directory / "regression") if (directory / "regression" / "strengths.json").exists() else None
        neat = NeatEstimator.load(directory / "neat") if (directory / "neat" / "genome.pickle").exists() else None
        return cls(regression, neat)

    @property
    def available(self) -> bool:
        return self.regression is not None or self.neat is not None

    def win_chances(self, card_ids_a, card_ids_b) -> dict[str, float]:
        """Chance that deck A beats deck B per model; a deck with an unknown card gets no answer."""
        chances = {}
        for name, model in (("regression", self.regression), ("neat", self.neat)):
            if model is None:
                continue
            try:
                chances[name] = model.win_probability_for_cards(card_ids_a, card_ids_b)
            except ValueError:
                pass
        return chances
