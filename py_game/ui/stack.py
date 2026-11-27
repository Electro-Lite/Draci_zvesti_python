"""Place text lines top to bottom without hand-tuned pixel offsets.

Screens used to move down with ``y += metrics.font_normal`` and similar sums,
which collide or leave gaps as soon as two lines use different font sizes. A
``Stack`` moves down by the measured height of each line's own font instead, so
what has been drawn so far is simply ``stack.height``.

A stack created with ``drawing=False`` only measures: it moves down exactly as a
drawing one would but puts nothing on screen. Run the same content code through
one first to learn how tall a panel has to be.
"""

from __future__ import annotations

import pygame as pg

from py_game.ui.text import wrap_text


class Stack:
    def __init__(self, game, x: int, y: int, width: int, *, drawing: bool = True):
        self.game = game
        self.x = x
        self.width = width
        self.drawing = drawing
        self.top = y
        self.y = y  # top of the next line

    @property
    def height(self) -> int:
        return self.y - self.top

    def space(self, amount: int | None = None) -> None:
        self.y += self.game.layout.gap if amount is None else amount

    def line(self, text, size, color=None, *, heading=False, x=None, width=None, center=False) -> None:
        height = self.game.text_height(size, heading)
        if self.drawing and center:
            self.game.draw_text(
                text, size, self.x + self.width / 2, self.y + height / 2, color, heading,
                self.width if width is None else width,
            )
        elif self.drawing:
            self.game.draw_text_left(
                text, size, self.x if x is None else x, self.y + height / 2,
                color, self.width if width is None else width, heading,
            )
        self.y += height

    def cells(self, items, size) -> None:
        """One line split into equal columns; ``items`` are (text, color) pairs."""
        height = self.game.text_height(size)
        column = self.width // len(items)
        if self.drawing:
            for index, (text, color) in enumerate(items):
                self.game.draw_text_left(
                    text, size, self.x + index * column, self.y + height / 2, color, column,
                )
        self.y += height

    def row(self, label, value, label_size, value_size, label_color, value_color, split=0.58, min_height=0) -> None:
        """A label with a value column that starts at ``split`` of the width; a row is never shorter than ``min_height``."""
        height = max(self.game.text_height(label_size), self.game.text_height(value_size), min_height)
        if self.drawing:
            middle = self.y + height / 2
            value_x = self.x + int(self.width * split)
            self.game.draw_text_left(label, label_size, self.x, middle, label_color, value_x - self.x - self.game.layout.gap // 2)
            self.game.draw_text_left(value, value_size, value_x, middle, value_color, self.x + self.width - value_x)
        self.y += height

    def wrapped(self, text, size, color, max_lines=3) -> None:
        lines = wrap_text(self.game._text_font(size), text, self.width)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = lines[-1].rstrip(" .,;") + "…"
        for line in lines:
            self.line(line, size, color)

    def block(self, height: int, paint=None) -> None:
        """Reserve ``height`` for a graphic; ``paint(rect)`` draws it (it is not called when only measuring)."""
        if self.drawing and paint is not None:
            paint(pg.Rect(self.x, self.y, self.width, height))
        self.y += height

    def rule(self, color) -> None:
        if self.drawing:
            pg.draw.line(self.game.display, color, (self.x, self.y), (self.x + self.width, self.y))
