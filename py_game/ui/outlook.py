"""The win chance shown before a match: the card-strength regression, then the NEAT estimate under it."""

from __future__ import annotations

from functools import lru_cache

import pygame as pg

from neat_ai.estimator.outlook import Outlook
from py_game.match_setup import TRAINED_AI_DIR


@lru_cache(maxsize=1)
def load_outlook() -> Outlook:
    """Both estimators from trained_ai/estimator, loaded once; missing ones are left out."""
    return Outlook.load(TRAINED_AI_DIR / "estimator")


def outlook_chances(deck_1, deck_2) -> list[tuple[str, float]]:
    """(label key, chance that deck 1 wins) for each available estimator, regression first."""
    outlook = load_outlook()
    if deck_1 is None or deck_2 is None or not outlook.available:
        return []
    chances = outlook.win_chances([str(card.id) for card in deck_1.cards], [str(card.id) for card in deck_2.cards])
    return [(key, chances[model]) for model, key in (("regression", "outlook_label_regression"), ("neat", "outlook_label_neat")) if model in chances]


def outlook_lines(game, deck_1, deck_2, names) -> list[str]:
    """One sentence per estimator naming both sides, for screens without a panel per player."""
    lines = []
    for key, first_chance in outlook_chances(deck_1, deck_2):
        first = round(first_chance * 100)
        text = "outlook_regression" if key == "outlook_label_regression" else "outlook_neat"
        lines.append(game.tr(text, first_name=names[0], second_name=names[1], first=first, second=100 - first))
    return lines


def line_height(metrics) -> int:
    return round(metrics.font_small * 1.25)


def draw_corner_chances(game, chances, right, top) -> None:
    """Each estimator's win chance for one player, right-aligned on `right`, the first line at height top."""
    size, step = game.layout.font_small, line_height(game.layout)
    font = pg.font.Font(game.font_name, size)
    for index, (key, chance) in enumerate(chances):
        text = game.tr("outlook_chance", label=game.tr(key), percent=round(chance * 100))
        game.draw_text(
            text, size, right - font.size(text)[0] // 2, top + index * step + step // 2,
            game.palette.text if index == 0 else game.palette.muted,
        )


def draw_outlook(game, lines, center_x, top) -> None:
    """The lines centred on center_x, the first one at height top."""
    step = line_height(game.layout)
    for index, line in enumerate(lines):
        game.draw_text(line, game.layout.font_small, center_x, top + index * step, game.palette.text if index == 0 else game.palette.muted)
