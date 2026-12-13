"""The trained estimator: win probability of one deck against another.

A deck is an array with the copies of each card in vocabulary order (see
data.card_vocabulary), so any deck can be rated, also one nobody has played.
The answer is symmetric by construction: p(A, B) + p(B, A) = 1.
"""

from __future__ import annotations

import json
import pickle
import tempfile
from pathlib import Path

import neat
import numpy as np

from neat_ai.estimator.data import deck_array, encode

CONFIG_TEMPLATE = Path(__file__).with_name("neat_estimator_config.txt")


def make_config(card_count: int, pop_size: int | None = None) -> neat.Config:
    text = CONFIG_TEMPLATE.read_text(encoding="utf-8").format(inputs=card_count * 2)
    if pop_size is not None:
        text = text.replace("pop_size              = 100", f"pop_size              = {pop_size}")
    return _config_from_text(text)


def _config_from_text(text: str) -> neat.Config:
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as handle:
        handle.write(text)
    try:
        return neat.Config(
            neat.DefaultGenome, neat.DefaultReproduction, neat.DefaultSpeciesSet, neat.DefaultStagnation, handle.name
        )
    finally:
        Path(handle.name).unlink()


class NeatEstimator:
    def __init__(self, genome, config, vocabulary):
        self.genome, self.config, self.vocabulary = genome, config, list(vocabulary)
        self.network = neat.nn.FeedForwardNetwork.create(genome, config)

    def _raw(self, deck_a, deck_b) -> float:
        return self.network.activate(encode(deck_a, deck_b))[0]

    def win_probability(self, deck_a, deck_b) -> float:
        """Chance that deck A beats deck B (a draw counts as half a win)."""
        return 0.5 * (self._raw(deck_a, deck_b) + 1.0 - self._raw(deck_b, deck_a))

    def predict(self, decks_a, decks_b) -> np.ndarray:
        return np.array([self.win_probability(a, b) for a, b in zip(decks_a, decks_b)])

    def win_probability_for_cards(self, card_ids_a, card_ids_b) -> float:
        """Same, for decks given as lists of card ids."""
        deck_a, deck_b = deck_array(card_ids_a, self.vocabulary), deck_array(card_ids_b, self.vocabulary)
        if deck_a is None or deck_b is None:
            raise ValueError("A deck uses a card that is not in the estimator's vocabulary")
        return self.win_probability(deck_a, deck_b)

    def save(self, directory, metrics: dict | None = None) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "genome.pickle").write_bytes(pickle.dumps(self.genome))
        self.config.save(str(directory / "config.txt"))
        (directory / "vocabulary.json").write_text(json.dumps(self.vocabulary, ensure_ascii=False), encoding="utf-8")
        if metrics:
            (directory / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, directory) -> "NeatEstimator":
        """Load an estimator saved by `save`. The pickle is trusted-local only."""
        directory = Path(directory)
        vocabulary = json.loads((directory / "vocabulary.json").read_text(encoding="utf-8"))
        config = neat.Config(
            neat.DefaultGenome, neat.DefaultReproduction, neat.DefaultSpeciesSet, neat.DefaultStagnation,
            str(directory / "config.txt"),
        )
        return cls(pickle.loads((directory / "genome.pickle").read_bytes()), config, vocabulary)
