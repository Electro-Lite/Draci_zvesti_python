import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame as pg

from py_game.ui.layout import LayoutMetrics
from py_game.ui.stack import Stack


class StackTests(unittest.TestCase):
    def setUp(self):
        pg.font.init()
        self.drawn = []  # (text, size, x, centre_y)
        self.painted = []  # rectangles handed to Stack.block painters
        font = lambda size, heading=False: pg.font.Font(None, size)
        self.game = SimpleNamespace(
            layout=LayoutMetrics.from_size(1280, 720),
            display=pg.Surface((400, 400)),
            text_height=lambda size, heading=False: font(size).get_linesize(),
            _text_font=lambda size: font(size),
            draw_text_left=lambda text, size, x, y, color=None, width=None, heading=False: self.drawn.append(
                (text, size, x, y)
            ),
            draw_text=lambda text, size, x, y, color=None, heading=False, max_width=None: self.drawn.append(
                (text, size, x, y)
            ),
        )

    def height(self, size):
        return self.game.text_height(size)

    def test_lines_of_different_sizes_never_overlap(self):
        stack = Stack(self.game, 10, 20, 300)
        for size in (40, 12, 28, 12):
            stack.line("x", size)
        for (_, size_a, _, y_a), (_, size_b, _, y_b) in zip(self.drawn, self.drawn[1:]):
            bottom_of_first = y_a + self.height(size_a) / 2
            top_of_second = y_b - self.height(size_b) / 2
            self.assertAlmostEqual(bottom_of_first, top_of_second)

    def test_height_is_what_was_drawn_so_far(self):
        stack = Stack(self.game, 0, 50, 300)
        stack.line("a", 30)
        stack.space(7)
        stack.line("b", 20)
        self.assertEqual(stack.height, self.height(30) + 7 + self.height(20))

    def test_row_is_never_shorter_than_its_text_or_its_minimum(self):
        stack = Stack(self.game, 0, 0, 300)
        stack.row("label", "value", 12, 12, None, None, min_height=40)
        self.assertEqual(stack.height, 40)
        stack.row("label", "value", 60, 12, None, None, min_height=10)
        self.assertEqual(stack.height, 40 + self.height(60))

    def test_row_value_column_starts_at_the_split(self):
        stack = Stack(self.game, 100, 0, 200)
        stack.row("label", "value", 12, 12, None, None, split=0.5)
        label, value = self.drawn
        self.assertEqual(label[2], 100)
        self.assertEqual(value[2], 200)

    def test_cells_share_the_width_equally_on_one_line(self):
        stack = Stack(self.game, 0, 0, 300)
        stack.cells((("a", None), ("b", None), ("c", None)), 20)
        self.assertEqual([x for _, _, x, _ in self.drawn], [0, 100, 200])
        self.assertEqual(len({y for _, _, _, y in self.drawn}), 1)
        self.assertEqual(stack.height, self.height(20))

    def test_wrapped_text_is_cut_to_max_lines_with_an_ellipsis(self):
        stack = Stack(self.game, 0, 0, 120)
        stack.wrapped("one two three four five six seven eight nine ten", 20, None, max_lines=2)
        self.assertEqual(len(self.drawn), 2)
        self.assertTrue(self.drawn[-1][0].endswith("…"))

    def test_short_wrapped_text_is_not_marked_as_cut(self):
        stack = Stack(self.game, 0, 0, 300)
        stack.wrapped("short note", 20, None, max_lines=3)
        self.assertEqual([text for text, *_ in self.drawn], ["short note"])

    def test_a_measuring_stack_moves_like_a_drawing_one_but_draws_nothing(self):
        def fill(stack):
            stack.line("title", 30, None, heading=True)
            stack.space()
            stack.cells((("a", None), ("b", None)), 14)
            stack.row("label", "value", 12, 18, None, None, min_height=30)
            stack.wrapped("one two three four five six seven eight", 20, None, max_lines=2)
            stack.block(25, lambda rect: self.painted.append(rect))
            stack.rule((90, 90, 90))

        measuring = Stack(self.game, 0, 0, 120, drawing=False)
        fill(measuring)
        self.assertEqual((self.drawn, self.painted), ([], []))

        drawing = Stack(self.game, 0, 0, 120)
        fill(drawing)
        self.assertEqual(measuring.height, drawing.height)
        self.assertTrue(self.drawn and self.painted)

    def test_a_centred_line_is_centred_on_the_stack_width(self):
        stack = Stack(self.game, 100, 0, 200)
        stack.line("Title", 30, center=True)
        stack.line("Subtitle", 12, center=True)
        self.assertEqual([x for _, _, x, _ in self.drawn], [200, 200])
        self.assertAlmostEqual(self.drawn[0][3], self.height(30) / 2)
        self.assertAlmostEqual(self.drawn[1][3], self.height(30) + self.height(12) / 2)

    def test_block_hands_its_rectangle_to_the_painter(self):
        stack = Stack(self.game, 10, 40, 200)
        stack.line("a", 20)
        stack.block(30, lambda rect: self.painted.append(tuple(rect)))
        self.assertEqual(self.painted, [(10, 40 + self.height(20), 200, 30)])
        self.assertEqual(stack.height, self.height(20) + 30)


if __name__ == "__main__":
    unittest.main()
