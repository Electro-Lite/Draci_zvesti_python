"""Measured deck-vs-deck results from train.db as card-count arrays.

Holdout games count in full. Training games count little (TRAINING_WEIGHT) and
only from the last inner generations, but they reach decks that were never
evaluated on holdout games. Results are merged by deck composition, so one deck
played in several runs becomes one row.
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from cards.card_type import CardType

TRAINING_WEIGHT = 0.2  # training games are played by controllers that are still learning
LAST_INNER_GENERATIONS = 3  # which training games to use: the last few of each pairing
# A card that was merged into another one after some runs were stored.
CARD_ALIASES = {"Inosuv fanatik_1": "Innosuv Fanatik_1"}
COPY_SCALE = 4.0  # at most four copies of a card in a deck


def card_vocabulary(cards=None) -> list[str]:
    """Ids of all player cards in a fixed order; position i of a deck array is card i."""
    if cards is None:
        from utils.database_utils import DBUtil

        cards = DBUtil().get_all_cards()
    return sorted(str(card.id) for card in cards if card.type == CardType.PLAYER)


def deck_array(card_ids, vocabulary) -> np.ndarray | None:
    """Copies of each card, or None when the deck uses a card that no longer exists."""
    index = {card_id: i for i, card_id in enumerate(vocabulary)}
    counts = np.zeros(len(vocabulary), dtype=np.int16)
    for card_id in card_ids:
        position = index.get(CARD_ALIASES.get(card_id, card_id))
        if position is None:
            return None
        counts[position] += 1
    return counts


def encode(deck_a, deck_b) -> np.ndarray:
    """The network input for 'deck A against deck B' (works on one pair or a batch)."""
    return np.concatenate([np.asarray(deck_a), np.asarray(deck_b)], axis=-1) / COPY_SCALE


def open_readonly(path) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    connection.execute("PRAGMA query_only = ON")
    connection.execute("PRAGMA cache_size = -65536")
    return connection


@dataclass
class Dataset:
    """One row per pair of decks: both card arrays and what happened between them."""

    deck_a: np.ndarray  # (rows, cards)
    deck_b: np.ndarray
    wins_a: np.ndarray
    wins_b: np.ndarray
    draws: np.ndarray

    def __len__(self):
        return len(self.wins_a)

    @property
    def games(self) -> np.ndarray:
        return self.wins_a + self.wins_b + self.draws

    @property
    def target(self) -> np.ndarray:
        """Share of the games deck A won, a draw counting as half."""
        return (self.wins_a + 0.5 * self.draws) / self.games

    def subset(self, mask) -> "Dataset":
        return Dataset(self.deck_a[mask], self.deck_b[mask], self.wins_a[mask], self.wins_b[mask], self.draws[mask])


def late_training_games(connection):
    """Games from the last inner generations of each pairing, when the controllers had learned most.

    Games without a winner are left out: most training games are cut-off stalemates, and counting them
    as draws would pull every label toward 0.5.

    Training games never swap seats (deck 1 always sits first). That favours deck 1 by about one
    point (player 1 wins 51% of decided holdout games), which is small next to the noise, so it is ignored.
    """
    by_pairing = defaultdict(list)
    games = connection.execute(
        "SELECT match_dbt_guid, gen, seat_swap, winner_id, COUNT(*) FROM pc_match "
        "WHERE phase = 'training' AND winner_id IS NOT NULL GROUP BY match_dbt_guid, gen, seat_swap, winner_id"
    )
    for guid, generation, seat_swap, winner_id, count in games:
        by_pairing[guid].append((generation, bool(seat_swap), winner_id, count))
    for guid, rows in by_pairing.items():
        last = max(row[0] for row in rows)
        recent = [row for row in rows if row[0] > last - LAST_INNER_GENERATIONS]
        for _, seat_swap, winner_id, count in recent:
            yield guid, seat_swap, winner_id, count


def load_results(connection, vocabulary):
    """Return (holdout, training, decks, skipped_decks).

    holdout and training map a pair of decks to [wins of the first, wins of the second, draws];
    decks maps each deck's key to its card-count array.
    """
    pairing = {
        guid: (deck_1, deck_2)
        for guid, deck_1, deck_2 in connection.execute("SELECT guid, deck_1, deck_2 FROM match_dbt")
    }
    cards = defaultdict(list)
    for deck_id, card_id in connection.execute("SELECT deck_id, card_id FROM ai_training_deck_lines"):
        cards[deck_id].append(card_id)
    arrays = {deck_id: deck_array(ids, vocabulary) for deck_id, ids in cards.items()}
    decks = {}

    def count(games, weight):
        merged = defaultdict(lambda: [0.0, 0.0, 0.0])
        for guid, seat_swap, winner_id, number in games:
            ids = pairing.get(guid)
            if ids is None or arrays.get(ids[0]) is None or arrays.get(ids[1]) is None:
                continue
            first, second = arrays[ids[0]], arrays[ids[1]]
            key_first, key_second = first.tobytes(), second.tobytes()
            decks[key_first], decks[key_second] = first, second
            first_player = 2 if seat_swap else 1  # deck 1 sits in seat 2 when the seats are swapped
            # Slot 0 counts wins of the deck with the smaller key, slot 1 the other deck, slot 2 draws.
            if key_first <= key_second:
                row, first_slot, second_slot = merged[(key_first, key_second)], 0, 1
            else:
                row, first_slot, second_slot = merged[(key_second, key_first)], 1, 0
            slot = 2 if winner_id is None else (first_slot if winner_id == first_player else second_slot)
            row[slot] += number * weight
        return merged

    holdout_games = connection.execute(
        "SELECT match_dbt_guid, seat_swap, winner_id, COUNT(*) FROM pc_match "
        "WHERE phase LIKE 'holdout%' GROUP BY match_dbt_guid, seat_swap, winner_id"
    )
    holdout = count(holdout_games, 1.0)
    training = count(late_training_games(connection), TRAINING_WEIGHT)
    skipped = sum(array is None for array in arrays.values())
    return holdout, training, decks, skipped


def build_dataset(decks, *results, min_games: float = 100) -> Dataset:
    """One row per deck pair, adding up the given results; pairs with fewer games are dropped."""
    total = defaultdict(lambda: [0.0, 0.0, 0.0])
    for result in results:
        for pair, wins in result.items():
            for slot in range(3):
                total[pair][slot] += wins[slot]
    rows = [(decks[a], decks[b], *wins) for (a, b), wins in total.items() if sum(wins) >= min_games]
    if not rows:
        raise ValueError(f"No deck pair has at least {min_games} games")
    return Dataset(
        np.stack([row[0] for row in rows]),
        np.stack([row[1] for row in rows]),
        np.array([row[2] for row in rows]),
        np.array([row[3] for row in rows]),
        np.array([row[4] for row in rows]),
    )


def load_splits(train_db, vocabulary=None, min_games: int = 100, test_fraction: float = 0.2, seed: int = 1):
    """(train, tests): train has holdout and late training games; tests maps a name to a set of unseen decks.

    The two test sets use the same test decks. The holdout one has the reliable labels; the training one
    also reaches unusual decks that never got a holdout evaluation, but its labels are noisier.
    """
    vocabulary = vocabulary or card_vocabulary()
    connection = open_readonly(train_db)
    try:
        holdout, training, decks, skipped = load_results(connection, vocabulary)
    finally:
        connection.close()
    if skipped:
        print(f"Skipped {skipped} stored decks that use cards that no longer exist")
    train, _ = split_by_deck(build_dataset(decks, holdout, training, min_games=min_games), test_fraction, seed)
    tests = {
        "holdout games (reliable)": split_by_deck(build_dataset(decks, holdout, min_games=min_games), test_fraction, seed)[1],
        "training games (noisy, more unusual decks)": split_by_deck(
            build_dataset(decks, training, min_games=min_games * TRAINING_WEIGHT), test_fraction, seed
        )[1],
    }
    return train, tests


def split_by_deck(dataset: Dataset, test_fraction: float = 0.2, seed: int = 1):
    """Train and test sets that share no deck, so the test shows how well unseen decks are predicted.

    A pair with one deck on each side of the split is dropped.
    """

    def is_test(deck) -> bool:
        digest = hashlib.md5(f"{seed}".encode() + deck.tobytes()).digest()
        return int.from_bytes(digest[:4], "big") / 2**32 < test_fraction

    cache = {}

    def side(deck):
        key = deck.tobytes()
        if key not in cache:
            cache[key] = is_test(deck)
        return cache[key]

    a_test = np.array([side(deck) for deck in dataset.deck_a])
    b_test = np.array([side(deck) for deck in dataset.deck_b])
    return dataset.subset(~a_test & ~b_test), dataset.subset(a_test & b_test)


def deck_count(dataset: Dataset) -> int:
    return len({deck.tobytes() for deck in (*dataset.deck_a, *dataset.deck_b)})
