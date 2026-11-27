import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from py_game import visual_audit, visual_review


class FindIssuesTests(unittest.TestCase):
    SIZE = (400, 300)

    def kinds(self, texts, rects=(), shrinks=()):
        return {issue[0] for issue in visual_audit.find_issues(self.SIZE, texts, list(rects), list(shrinks))}

    def test_text_inside_its_box_is_clean(self):
        self.assertEqual(self.kinds([("Play", pg.Rect(20, 20, 60, 20))], [pg.Rect(10, 10, 120, 40)]), set())

    def test_text_that_sticks_out_of_its_box_is_a_spill(self):
        self.assertIn("spill", self.kinds([("Settings", pg.Rect(20, 20, 150, 20))], [pg.Rect(10, 10, 100, 40)]))

    def test_two_texts_on_top_of_each_other_overlap(self):
        texts = [("Title", pg.Rect(20, 20, 100, 20)), ("Caption", pg.Rect(30, 24, 100, 20))]
        self.assertIn("overlap", self.kinds(texts))

    def test_text_below_another_does_not_overlap(self):
        texts = [("Title", pg.Rect(20, 20, 100, 20)), ("Caption", pg.Rect(20, 42, 100, 20))]
        self.assertEqual(self.kinds(texts), set())

    def test_offscreen_truncated_and_shrunk_text_is_reported(self):
        kinds = self.kinds(
            [("Far away", pg.Rect(380, 20, 60, 20)), ("A long label...", pg.Rect(10, 100, 90, 20))],
            shrinks=[("Tiny", 0.5), ("Fine", 0.95)],
        )
        self.assertEqual(kinds, {"offscreen", "truncated", "shrunk"})

    def test_text_under_a_later_large_panel_is_not_on_screen(self):
        under = [("Behind", pg.Rect(20, 20, 150, 20)), ("Other", pg.Rect(30, 24, 150, 20))]
        dialog = pg.Rect(10, 10, 300, 200)
        issues = lambda filled: {i[0] for i in visual_audit.find_issues(self.SIZE, under, [], [], filled)}
        self.assertEqual(issues([(2, 0, dialog)]), set())
        # a panel drawn first does not hide the text drawn on it
        self.assertIn("overlap", issues([(0, 0, dialog)]))
        # a small box hides nothing
        self.assertIn("overlap", issues([(2, 0, pg.Rect(10, 10, 40, 30))]))

    def test_page_text_half_under_a_dialog_does_not_overlap_the_dialog_text(self):
        page = ("Page button", pg.Rect(60, 100, 120, 20))  # sticks out left of the dialog
        dialog_text = ("Seed set", pg.Rect(100, 100, 120, 20))
        dialog = pg.Rect(90, 10, 300, 280)
        found = lambda filled: {i[0] for i in visual_audit.find_issues(self.SIZE, [page, dialog_text], [], [], filled)}
        self.assertIn("overlap", found([]))
        self.assertEqual(found([(1, 0, dialog)]), set())

    def test_boxes_under_a_later_large_panel_cannot_make_its_text_spill(self):
        page_button = pg.Rect(300, 200, 60, 30)  # drawn before the dialog, under the title
        title = [("Dialog title", pg.Rect(310, 205, 80, 20))]
        dialog = pg.Rect(10, 10, 380, 280)
        spill = lambda filled: "spill" in {i[0] for i in visual_audit.find_issues(self.SIZE, title, [page_button], [], filled)}
        self.assertTrue(spill([]))
        self.assertFalse(spill([(0, 1, dialog)]))

    def test_new_issues_lists_only_what_the_baseline_lacked(self):
        old = {"language": "en", "size": [800, 600], "screen": "_main", "kind": "spill", "text": "a"}
        fresh = dict(old, text="b")
        self.assertEqual(visual_audit.new_issues([old, fresh], [old]), [fresh])


class RunAuditTests(unittest.TestCase):
    def test_a_screen_renders_and_pygame_is_left_as_it_was(self):
        self.addCleanup(pg.init)  # run_audit quits pygame like visual_review.generate does
        font, surface, draw_rect = pg.font.Font, pg.Surface, pg.draw.rect

        issues, errors = visual_audit.run_audit(sizes=((1280, 720),), languages=("en",), screens={"_main"})

        self.assertEqual(errors, [])
        self.assertIsInstance(issues, list)
        self.assertIs(pg.font.Font, font)
        self.assertIs(pg.Surface, surface)
        self.assertIs(pg.draw.rect, draw_rect)

    def test_every_review_screen_is_registered_once(self):
        names = [renderer.__name__ for renderer in visual_review.RENDERERS]
        self.assertEqual(len(names), len(set(names)))


if __name__ == "__main__":
    unittest.main()
