import sqlite3
import tempfile
import unittest
import unittest.mock

import neat
import numpy as np

from neat_ai.estimator.data import (
    build_dataset,
    deck_array,
    encode,
    load_results,
    split_by_deck,
)
from neat_ai.estimator.estimator import NeatEstimator, make_config
from neat_ai.estimator.outlook import Outlook
from neat_ai.estimator.regression import CardStrength
from py_game.language import CzechLanguage, EnglishLanguage
from py_game.ui import outlook as outlook_ui

VOCABULARY = ["A_1", "B_1", "C_1"]


def synthetic_database():
    db = sqlite3.connect(":memory:")
    db.executescript(
        """
        CREATE TABLE match_dbt (guid TEXT, deck_1 TEXT, deck_2 TEXT);
        CREATE TABLE pc_match (match_dbt_guid TEXT, phase TEXT, seat_swap INT, winner_id INT, gen INT);
        CREATE TABLE ai_training_deck_lines (deck_id TEXT, card_id TEXT, position INT);
        """
    )
    decks = {"d1": ["A_1", "A_1", "B_1"], "d2": ["B_1", "C_1"], "gone": ["A_1", "Deleted_1"]}
    for deck_id, cards in decks.items():
        db.executemany("INSERT INTO ai_training_deck_lines VALUES (?, ?, ?)", [(deck_id, c, i) for i, c in enumerate(cards)])
    db.executemany("INSERT INTO match_dbt VALUES (?, ?, ?)", [("g1", "d1", "d2"), ("g2", "d2", "d1"), ("g3", "d1", "gone")])
    games = (
        [("g1", "holdout", 0, 1, 1)] * 3      # deck 1 is seat 1 and wins
        + [("g1", "holdout", 1, 1, 1)]        # seats swapped: seat 1 is deck 2, which wins
        + [("g1", "holdout_early", 1, 2, 1)] * 2  # seats swapped: seat 2 is deck 1, which wins
        + [("g1", "holdout", 0, None, 1)]     # a draw
        + [("g2", "holdout", 0, 1, 1)] * 4    # the same pair stored the other way round: d2 wins
        + [("g3", "holdout", 0, 1, 1)] * 9    # uses a card that no longer exists
        # training games: only the last three inner generations of each pairing count
        + [("g1", "training", 0, 1, 1)] * 100 + [("g1", "training", 0, 1, 2)] * 100
        + [("g1", "training", 0, 1, generation) for generation in (3, 4, 5)] * 10   # deck 1 wins in seat 1
        + [("g1", "training", 1, 2, generation) for generation in (3, 4, 5)] * 10   # and in seat 2
        + [("g2", "training", 0, 1, 1)] * 500  # a pairing with a single generation: all of it counts (deck 2 of g1 wins)
    )
    db.executemany("INSERT INTO pc_match VALUES (?, ?, ?, ?, ?)", games)
    return db


class EstimatorDataTests(unittest.TestCase):
    def test_results_follow_the_seats_and_merge_both_orders_of_a_pair(self):
        holdout, training, decks, skipped = load_results(synthetic_database(), VOCABULARY)
        self.assertEqual(skipped, 1)
        d1 = deck_array(["A_1", "A_1", "B_1"], VOCABULARY).tobytes()
        ((first, second), wins), = holdout.items()
        d1_wins, d2_wins = (wins[0], wins[1]) if first == d1 else (wins[1], wins[0])
        self.assertEqual((d1_wins, d2_wins, wins[2]), (5, 5, 1))

    def test_training_games_count_less_and_only_the_last_generations_of_each_pairing(self):
        _, training, _, _ = load_results(synthetic_database(), VOCABULARY)
        d1 = deck_array(["A_1", "A_1", "B_1"], VOCABULARY).tobytes()
        ((first, _), wins), = training.items()  # both pairings are the same two decks
        d1_wins, d2_wins = (wins[0], wins[1]) if first == d1 else (wins[1], wins[0])
        self.assertAlmostEqual(d1_wins, 60 * 0.2)  # 3 generations x (10 + 10) games x weight 0.2
        self.assertAlmostEqual(d2_wins, 500 * 0.2)

    def test_target_counts_a_draw_as_half_and_small_pairs_are_dropped(self):
        holdout, _, decks, _ = load_results(synthetic_database(), VOCABULARY)
        dataset = build_dataset(decks, holdout, min_games=11)
        self.assertEqual(float(dataset.games[0]), 11.0)
        self.assertAlmostEqual(float(dataset.target[0]), 0.5)
        with self.assertRaises(ValueError):
            build_dataset(decks, holdout, min_games=12)

    def test_split_shares_no_deck_between_train_and_test(self):
        rng = np.random.default_rng(0)
        arrays = rng.integers(0, 3, size=(40, 3)).astype(np.int16)
        decks = {array.tobytes(): array for array in arrays}
        pairs = {tuple(sorted((arrays[a].tobytes(), arrays[b].tobytes()))): [60, 40, 0] for a, b in rng.integers(0, 40, size=(300, 2))}
        train, test = split_by_deck(build_dataset(decks, pairs, min_games=1), 0.3, seed=1)
        seen = {d.tobytes() for d in (*train.deck_a, *train.deck_b)}
        held_out = {d.tobytes() for d in (*test.deck_a, *test.deck_b)}
        self.assertTrue(train.deck_a.shape[0] and test.deck_a.shape[0])
        self.assertFalse(seen & held_out)


class NeatEstimatorTests(unittest.TestCase):
    def _estimator(self):
        config = make_config(len(VOCABULARY), pop_size=5)
        genome = next(iter(neat.Population(config).population.values()))
        return NeatEstimator(genome, config, VOCABULARY)

    def test_prediction_is_symmetric_and_a_probability(self):
        estimator = self._estimator()
        a, b = np.array([2, 1, 0]), np.array([0, 1, 2])
        p = estimator.win_probability(a, b)
        self.assertTrue(0 < p < 1)
        self.assertAlmostEqual(p + estimator.win_probability(b, a), 1.0)
        self.assertAlmostEqual(estimator.win_probability(a, a), 0.5)

    def test_decks_can_be_given_as_card_ids_and_survive_saving(self):
        estimator = self._estimator()
        before = estimator.win_probability_for_cards(["A_1", "B_1"], ["C_1"])
        with tempfile.TemporaryDirectory() as directory:
            estimator.save(directory, {"test_log_loss": 0.69})
            loaded = NeatEstimator.load(directory)
        self.assertAlmostEqual(loaded.win_probability_for_cards(["A_1", "B_1"], ["C_1"]), before)
        with self.assertRaises(ValueError):
            estimator.win_probability_for_cards(["Unknown_1"], ["A_1"])

    def test_encoding_scales_copies_and_joins_both_decks(self):
        self.assertEqual(list(encode(np.array([4, 0]), np.array([2, 1]))), [1.0, 0.0, 0.5, 0.25])


class OutlookTests(unittest.TestCase):
    def _folder(self, with_neat=True):
        folder = tempfile.mkdtemp()
        CardStrength([0.5, 0.0, -0.5], VOCABULARY).save(f"{folder}/regression")
        if with_neat:
            config = make_config(len(VOCABULARY), pop_size=5)
            genome = next(iter(neat.Population(config).population.values()))
            NeatEstimator(genome, config, VOCABULARY).save(f"{folder}/neat")
        return folder

    def test_regression_prefers_the_deck_with_stronger_cards(self):
        regression = CardStrength([0.5, 0.0, -0.5], VOCABULARY)
        self.assertGreater(regression.win_probability_for_cards(["A_1", "A_1"], ["C_1", "B_1"]), 0.5)
        self.assertAlmostEqual(
            regression.win_probability_for_cards(["A_1"], ["C_1"]) + regression.win_probability_for_cards(["C_1"], ["A_1"]), 1.0
        )

    def test_outlook_uses_whichever_models_exist(self):
        both = Outlook.load(self._folder())
        self.assertEqual(sorted(both.win_chances(["A_1"], ["C_1"])), ["neat", "regression"])
        self.assertEqual(sorted(Outlook.load(self._folder(with_neat=False)).win_chances(["A_1"], ["C_1"])), ["regression"])
        empty = Outlook.load(tempfile.mkdtemp())
        self.assertFalse(empty.available)
        self.assertEqual(empty.win_chances(["A_1"], ["C_1"]), {})
        self.assertEqual(both.win_chances(["Unknown_1"], ["C_1"]), {})

    def test_screen_lines_name_both_sides_in_the_active_language(self):
        deck = lambda *ids: type("Deck", (), {"cards": [type("Card", (), {"id": i})() for i in ids]})()
        outlook_ui.load_outlook.cache_clear()
        with unittest.mock.patch.object(outlook_ui, "load_outlook", return_value=Outlook.load(self._folder())):
            for language, expected in ((EnglishLanguage(), "Card strengths: Red"), (CzechLanguage(), "Podle síly karet: Red")):
                game = type("Game", (), {"tr": staticmethod(language.text)})()
                lines = outlook_ui.outlook_lines(game, deck("A_1"), deck("C_1"), ("Red", "Blue"))
                self.assertEqual(len(lines), 2)
                self.assertTrue(lines[0].startswith(expected))
            self.assertEqual(outlook_ui.outlook_lines(game, None, deck("C_1"), ("Red", "Blue")), [])


if __name__ == "__main__":
    unittest.main()
