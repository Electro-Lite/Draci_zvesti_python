"""Train the NEAT win-rate estimator on measured results from train.db.

    python -m neat_ai.estimator.train --generations 50 --batch 1000 --workers 8

The test set shares no deck with the rest, so it shows how unseen decks are
predicted; it is only looked at once, at the end. A random 15% of the remaining
pairs is held back for choosing the genome to keep (the lowest validation loss).
By default every genome is scored on all training pairs each generation, so
fitness is comparable between generations. Long runs are started by the owner.
"""

from __future__ import annotations

import argparse
import multiprocessing
import time
from pathlib import Path

import neat
import numpy as np

from neat_ai.estimator.regression import fit_card_strength
from neat_ai.estimator.data import card_vocabulary, deck_count, load_splits
from neat_ai.estimator.estimator import NeatEstimator, make_config
from neat_ai.estimator.metrics import report, weighted_log_loss

TRAIN = None  # set in every worker process


def _use(train):
    global TRAIN
    TRAIN = train


def _score(genome, config, batch) -> float:
    rows = TRAIN.subset(batch)
    predicted = NeatEstimator(genome, config, []).predict(rows.deck_a, rows.deck_b)
    return -weighted_log_loss(predicted, rows)


class Tracker(neat.reporting.BaseReporter):
    """Remembers the genome with the lowest loss on decks it was not trained on."""

    def __init__(self, validation, vocabulary, every, output):
        self.validation, self.vocabulary, self.every, self.output = validation, vocabulary, every, output
        self.best, self.best_loss, self.generation, self.started = None, float("inf"), 0, time.time()

    def post_evaluate(self, config, population, species, best_genome):
        self.generation += 1
        estimator = NeatEstimator(best_genome, config, self.vocabulary)
        loss = weighted_log_loss(estimator.predict(self.validation.deck_a, self.validation.deck_b), self.validation)
        if loss < self.best_loss:
            self.best, self.best_loss = estimator, loss
            estimator.save(self.output, {"validation_log_loss": loss, "generation": self.generation})
        if self.generation % self.every == 0 or self.generation == 1:
            print(
                f"generation {self.generation:4}  batch score {best_genome.fitness:.4f}  validation log-loss {loss:.4f}"
                f"  (best {self.best_loss:.4f})  {time.time() - self.started:.0f}s",
                flush=True,
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--train-db", default="train.db")
    parser.add_argument("--output", default="trained_ai/estimator/latest")
    parser.add_argument("--min-games", type=int, default=100)
    parser.add_argument("--generations", type=int, default=50)
    parser.add_argument("--pop-size", type=int, default=100)
    parser.add_argument("--batch", type=int, default=0, help="training pairs per generation (0 = all of them)")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--report-every", type=int, default=5)
    args = parser.parse_args()

    vocabulary = card_vocabulary()
    rest, tests = load_splits(args.train_db, vocabulary, args.min_games, seed=args.seed)
    held_back = np.random.default_rng(args.seed + 1).random(len(rest)) < 0.15
    train, validation = rest.subset(~held_back), rest.subset(held_back)
    print(
        f"train {len(train)} pairs, validation {len(validation)} pairs (same decks, other pairs),"
        f" tests {[len(test) for test in tests.values()]} pairs on unseen decks"
    )
    config = make_config(len(vocabulary), args.pop_size)
    population = neat.Population(config)
    tracker = Tracker(validation, vocabulary, args.report_every, args.output)
    population.add_reporter(tracker)
    batch_size = min(args.batch, len(train)) if args.batch else len(train)
    generation = [0]
    _use(train)
    pool = multiprocessing.Pool(args.workers, initializer=_use, initargs=(train,)) if args.workers > 1 else None

    def evaluate(genomes, config):
        generation[0] += 1
        batch = np.random.default_rng(args.seed * 100_000 + generation[0]).permutation(len(train))[:batch_size]
        jobs = [(genome, config, batch) for _, genome in genomes]
        scores = pool.starmap(_score, jobs) if pool else [_score(*job) for job in jobs]
        for (_, genome), score in zip(genomes, scores):
            genome.fitness = score

    try:
        population.run(evaluate, args.generations)
    finally:
        if pool:
            pool.close()

    best = tracker.best
    strengths = fit_card_strength(train, vocabulary)
    for name, test in tests.items():
        print(f"\ntest on {name}: {len(test)} pairs / {deck_count(test)} unseen decks")
        print(report("NEAT estimator", best.predict(test.deck_a, test.deck_b), test))
        print(report("always 0.5", np.full(len(test), 0.5), test))
        print(report("card strengths (logistic)", strengths.predict_arrays(test.deck_a, test.deck_b), test))
    reliable = next(iter(tests.values()))
    metrics = {
        "validation_log_loss": tracker.best_loss,
        "test_log_loss": weighted_log_loss(best.predict(reliable.deck_a, reliable.deck_b), reliable),
        "generations": args.generations,
        "pairs": {"train": len(train), "validation": len(validation)},
    }
    best.save(Path(args.output), metrics)
    print(f"saved to {args.output}")


if __name__ == "__main__":
    main()
