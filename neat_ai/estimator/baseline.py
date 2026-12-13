"""Reference models the NEAT estimator has to beat, scored on decks it has never seen.

    python -m neat_ai.estimator.baseline [--train-db train.db] [--min-games 100]
"""

from __future__ import annotations

import argparse

import numpy as np

from neat_ai.estimator.data import card_vocabulary, deck_count, load_splits
from neat_ai.estimator.metrics import report
from neat_ai.estimator.regression import fit_card_strength


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--train-db", default="train.db")
    parser.add_argument("--min-games", type=int, default=100)
    parser.add_argument("--test-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--save", help="folder to save the card-strength model to (the game reads trained_ai/estimator/regression)")
    args = parser.parse_args()

    vocabulary = card_vocabulary()
    train, tests = load_splits(args.train_db, vocabulary, args.min_games, args.test_fraction, args.seed)
    print(f"train: {len(train)} pairs / {deck_count(train)} decks")
    mean = float(np.average(train.target, weights=train.games))
    model = fit_card_strength(train, vocabulary)
    for name, test in tests.items():
        print(f"\ntest on {name}: {len(test)} pairs / {deck_count(test)} unseen decks")
        print(report("always 0.5", np.full(len(test), 0.5), test))
        print(report("training mean", np.full(len(test), mean), test))
        print(report("card strengths (logistic)", model.predict_arrays(test.deck_a, test.deck_b), test))
    strongest = np.argsort(model.strengths)[::-1]
    print("strongest cards:", ", ".join(f"{vocabulary[i]} {model.strengths[i]:+.2f}" for i in strongest[:5]))
    if args.save:
        model.save(args.save)
        print(f"saved to {args.save}")
    print("weakest cards:  ", ", ".join(f"{vocabulary[i]} {model.strengths[i]:+.2f}" for i in strongest[-5:]))


if __name__ == "__main__":
    main()
