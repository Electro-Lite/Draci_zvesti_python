"""A compact strip of a deck's distinct cards, for screens that pick a deck."""

from __future__ import annotations

from math import ceil

import pygame as pg

from py_game.theme import BORDER_HAIRLINE, RADIUS_SM
from py_game.ui.deck_management import sorted_groups
from py_game.ui.layout import RectSpec


def _grid(count: int, width: int, height: int, gap: int) -> tuple[int, int, int]:
    """Columns, thumbnail width and height that make the thumbnails largest."""
    best = (1, 1, 1)
    for columns in range(1, max(1, count) + 1):
        rows = ceil(count / columns)
        thumb_w = min(
            (width - gap * (columns - 1)) // columns,
            ((height - gap * (rows - 1)) // rows) * 5 // 7,
        )
        if thumb_w > best[1]:
            best = (columns, thumb_w, thumb_w * 7 // 5)
    return best


def draw_deck_strip(game, rect: RectSpec, deck, empty_label: str) -> None:
    palette, metrics = game.palette, game.layout
    box = pg.Rect(rect.x, rect.y, rect.width, rect.height)
    pg.draw.rect(game.display, palette.panel, box, border_radius=RADIUS_SM)
    pg.draw.rect(game.display, palette.border, box, BORDER_HAIRLINE, border_radius=RADIUS_SM)
    groups = sorted_groups(deck.cards) if deck is not None else []
    if not groups:
        game.draw_text(empty_label, metrics.font_normal, box.centerx, box.centery, palette.muted, max_width=box.width - 16)
        return
    inner = box.inflate(-metrics.gap * 2, -metrics.gap * 2)
    gap = max(4, metrics.gap // 2)
    columns, thumb_w, thumb_h = _grid(len(groups), inner.width, inner.height, gap)
    rows = ceil(len(groups) / columns)
    grid_w = columns * thumb_w + (columns - 1) * gap
    grid_h = rows * thumb_h + (rows - 1) * gap
    left, top = inner.x + (inner.width - grid_w) // 2, inner.y + (inner.height - grid_h) // 2
    badge_font = max(11, metrics.font_small - 3)
    for index, (card, count) in enumerate(groups):
        x = left + (index % columns) * (thumb_w + gap)
        y = top + (index // columns) * (thumb_h + gap)
        game.display.blit(game.assets.image(getattr(card, "image", None), (thumb_w, thumb_h)), (x, y))
        if count > 1:
            badge = pg.Rect(0, 0, badge_font * 2, badge_font + 4)
            badge.bottomright = (x + thumb_w - 2, y + thumb_h - 2)
            pg.draw.rect(game.display, palette.panel, badge, border_radius=RADIUS_SM)
            game.draw_text(f"×{count}", badge_font, badge.centerx, badge.centery, palette.text)
