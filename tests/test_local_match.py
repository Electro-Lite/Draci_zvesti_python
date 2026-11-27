import unittest
from types import SimpleNamespace
from unittest.mock import patch

from py_game.match_setup import ControllerKind
from py_game.menu.basic_play_menu import BasicPlayMenu, PlayMenuState
from py_game.theme import PALETTE
from py_game.ui.layout import LayoutMetrics


def make_menu(width=1280, height=720):
    game = SimpleNamespace(
        DISPLAY_W=width,
        DISPLAY_H=height,
        TEXT_SMALL=16,
        TEXT_NORMAL=22,
        TEXT_LARGE=36,
        WHITE=PALETTE.text,
        palette=PALETTE,
        layout=LayoutMetrics.from_size(width, height),
        mouse_position=(0, 0),
        mouse_clicked=False,
        LEFT_KEY=False,
        RIGHT_KEY=False,
        UP_KEY=False,
        DOWN_KEY=False,
        START_KEY=False,
        BACK_KEY=False,
    )
    menu = BasicPlayMenu(game)
    menu.deck_options = [("a", "Deck A"), ("b", "Deck B")]
    menu._build_layout()
    return game, menu


def centre(rect):
    return rect.center


class LocalMatchLayoutTests(unittest.TestCase):
    def test_panels_and_buttons_stay_on_screen_at_common_sizes(self):
        for size in ((640, 480), (1024, 768), (1280, 720), (1920, 1080), (2560, 1440)):
            with self.subTest(size=size):
                game, menu = make_menu(*size)
                for panel in menu.panels.values():
                    rect = panel["rect"]
                    self.assertGreaterEqual(rect.x, 0)
                    self.assertLessEqual(rect.right, size[0])
                    self.assertLessEqual(panel["strip"].bottom, rect.bottom)
                    self.assertGreater(panel["strip"].height, 40)
                    for placed in panel["rows"]:
                        self.assertLessEqual(placed.rect.bottom, panel["strip"].y)
                for button in menu.buttons:
                    self.assertLessEqual(button.rect.bottom, size[1])
                left, right = menu.panels[1]["rect"], menu.panels[2]["rect"]
                self.assertLessEqual(left.right, right.x)


class LocalMatchInputTests(unittest.TestCase):
    def test_up_and_down_skip_the_model_row_unless_trained_ai(self):
        _game, menu = make_menu()
        menu.p1_controller_index = menu.controller_kinds.index(ControllerKind.HUMAN)
        menu.state_index = menu.states.index(PlayMenuState.P1_DECK)

        menu._move(1)
        self.assertEqual(menu.state, PlayMenuState.P2_CONTROLLER)  # P1_MODEL skipped
        menu._move(-1)
        self.assertEqual(menu.state, PlayMenuState.P1_DECK)

        menu.p1_controller_index = menu.controller_kinds.index(ControllerKind.TRAINED_AI)
        menu._move(1)
        self.assertEqual(menu.state, PlayMenuState.P1_MODEL)

    def test_clicking_a_controller_segment_selects_that_controller(self):
        game, menu = make_menu()
        placed = menu.panels[2]["rows"][0]
        segment = placed.parts["choice:2"]
        game.mouse_clicked = True
        game.mouse_position = centre(segment)

        menu.check_input()

        self.assertEqual(menu.p2_controller_index, 2)
        self.assertEqual(menu.state, PlayMenuState.P2_CONTROLLER)

    def test_clicking_the_deck_row_or_preview_opens_the_deck_chooser(self):
        game, menu = make_menu()
        for target in (
            menu.panels[1]["rows"][1].parts["box"],
            menu.panels[1]["strip"],
        ):
            with patch.object(menu, "_choose_deck") as choose:
                game.mouse_clicked = True
                game.mouse_position = centre(target)
                menu.check_input()
                choose.assert_called_once_with(1)
                self.assertEqual(menu.state, PlayMenuState.P1_DECK)

    def test_model_arrows_only_work_when_a_model_exists(self):
        game, menu = make_menu()
        model_row = menu.panels[1]["rows"][2]
        self.assertFalse(model_row.row.enabled)
        self.assertEqual(model_row.parts, {})

        menu.p1_controller_index = menu.controller_kinds.index(ControllerKind.TRAINED_AI)
        menu.artifacts[1] = [SimpleNamespace(), SimpleNamespace()]
        menu._build_layout()
        model_row = menu.panels[1]["rows"][2]
        game.mouse_clicked = True
        game.mouse_position = centre(model_row.parts["next"])
        menu.check_input()
        self.assertEqual(menu.p1_model_index, 1)

    def test_start_and_back_buttons_still_work_by_click(self):
        game, menu = make_menu()
        game.mouse_clicked = True
        with patch.object(menu, "_start_match") as start:
            game.mouse_position = centre(menu.buttons[0].rect)
            menu.check_input()
            start.assert_called_once_with()
        with patch.object(menu, "_return") as back:
            game.mouse_position = centre(menu.buttons[1].rect)
            menu.check_input()
            back.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
