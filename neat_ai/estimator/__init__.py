"""Win-rate estimator: predicts how often one deck beats another from the cards alone.

Decks are plain arrays (how many copies of each card, in vocabulary order), so
the estimator works for any deck, not only ones seen in training.

    python -m neat_ai.estimator.baseline     # simple reference models
    python -m neat_ai.estimator.train        # NEAT estimator (long runs are the owner's to start)
"""
