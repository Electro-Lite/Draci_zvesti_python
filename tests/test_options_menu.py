import unittest

import pygame as pg
from types import SimpleNamespace

from py_game.menu.options_menu import OptionsMenu
from py_game.settings import AppSettings
from py_game.ui.layout import RectSpec
from py_game.ui.layout import LayoutMetrics


def fake_game(width=1280, height=720, **settings):
    return SimpleNamespace(
        DISPLAY_W=width,
        DISPLAY_H=height,
        TEXT_SMALL=16,
        TEXT_NORMAL=24,
        TEXT_LARGE=40,
        layout=LayoutMetrics.from_size(width, height),
        settings=AppSettings(width=width, height=height, **settings),
        palette=SimpleNamespace(muted=(0, 0, 0), success=(0, 0, 0), danger=(0, 0, 0)),
        mouse_position=(0, 0),
        mouse_clicked=False,
        running=True,
        UP_KEY=False,
        DOWN_KEY=False,
        BACK_KEY=False,
        START_KEY=False,
        LEFT_KEY=False,
        RIGHT_KEY=False,
        mouse_released=False,
        reset_keys=lambda: None,
    )


def scripted_menu(game, *frames):
    """Return a menu whose dropdown loop replays one input dict per frame."""
    menu = OptionsMenu(game)
    remaining = list(frames)

    def begin_frame():
        for key in ("UP_KEY", "DOWN_KEY", "BACK_KEY", "START_KEY", "mouse_clicked"):
            setattr(game, key, False)
        for key, value in remaining.pop(0).items():
            setattr(game, key, value)

    menu.begin_frame = begin_frame
    menu._draw_resolution_dropdown = lambda buttons: None
    menu.blit_screen = lambda: None
    return menu


class SettingsFormTests(unittest.TestCase):
    def make_menu(self, width=1280, height=720):
        game = fake_game(width, height)
        game.apply_settings = lambda: None
        game.tr = lambda key, **values: key
        menu = OptionsMenu(game)
        menu._build_rows()
        return game, menu

    def test_clicking_a_language_segment_sets_that_language(self):
        game, menu = self.make_menu()
        menu.selected = 0
        game.language = None

        menu._edit(1, activate=True, part="choice:1")

        self.assertEqual(game.settings.language, "cs")
        self.assertEqual(game.language.name, "Čeština")

    def test_toggles_flip_on_enter_and_arrows(self):
        game, menu = self.make_menu()
        menu.selected = 1
        menu._edit(1, activate=True)
        self.assertTrue(game.settings.fullscreen)
        menu._edit(-1)
        self.assertFalse(game.settings.fullscreen)

    def test_slider_click_sets_a_quantized_value_and_enter_does_nothing(self):
        game, menu = self.make_menu()
        menu.selected = 3
        track = menu.placed[3].parts["track"]

        menu._edit(1, activate=True, part="track", point=(track.x + track.width // 2, track.y + 2))
        self.assertEqual(game.settings.master_volume, 50)
        menu._edit(1, activate=True, part="track", point=(track.right + 400, track.y))
        self.assertEqual(game.settings.master_volume, 100)
        menu._edit(1, activate=True)  # Enter: no change
        self.assertEqual(game.settings.master_volume, 100)
        menu._edit(-1)
        self.assertEqual(game.settings.master_volume, 95)

        menu.selected = 4
        menu._set_slider(4, 0.333)
        self.assertEqual(game.settings.ai_delay_ms % 50, 0)

    def test_dragging_a_slider_follows_the_mouse_until_release(self):
        game, menu = self.make_menu()
        track = menu.placed[3].parts["track"]
        game.mouse_clicked = True
        game.mouse_position = (track.x + track.width // 4, track.y + 2)
        menu.check_input()
        self.assertEqual(menu._dragging, 3)
        self.assertEqual(game.settings.master_volume, 25)

        game.mouse_clicked = False
        game.mouse_position = (track.x + track.width * 3 // 4, track.y + 2)
        menu.check_input()
        self.assertEqual(game.settings.master_volume, 75)
        game.mouse_released = True
        menu.check_input()
        self.assertIsNone(menu._dragging)

    def test_arrow_keys_do_not_trigger_reset_or_back(self):
        game, menu = self.make_menu()
        menu.return_to_previous = lambda: self.fail("Back must not run on an arrow key")
        menu.confirm_action = lambda *a, **k: self.fail("Reset must not run on an arrow key")
        for row in (OptionsMenu.FORM_ROWS, OptionsMenu.FORM_ROWS + 1):
            menu.selected = row
            game.LEFT_KEY = True
            menu.check_input()
            game.LEFT_KEY, game.RIGHT_KEY = False, True
            menu.check_input()
            game.RIGHT_KEY = False

    def test_every_kind_of_control_draws_in_both_states(self):
        from py_game.theme import PALETTE
        from py_game.ui.form import FormRow, draw_form, place_rows

        game, menu = self.make_menu()
        game.display = pg.Surface((1280, 720))
        game.palette = PALETTE
        game.draw_text_left = lambda *a, **k: None
        game.draw_text = lambda *a, **k: None
        for on in (False, True):
            rows = [
                FormRow("a", "A", "toggle", value="x", on=on),
                FormRow("b", "B", "choice", choices=("one", "two"), active=int(on)),
                FormRow("c", "C", "slider", value="1", fraction=1.0 if on else 0.0),
                FormRow("d", "D", "dropdown", value="v"),
                FormRow("e", "E", "field", value="v"),
            ]
            rects = game.layout.vertical_rows(5, RectSpec(100, 100, 900, 500))
            draw_form(game, place_rows(rows, rects, game.layout), selected=1)

    def test_every_control_fits_inside_its_row_at_common_sizes(self):
        for size in ((640, 480), (1024, 768), (1280, 720), (1920, 1080), (2560, 1440)):
            with self.subTest(size=size):
                _game, menu = self.make_menu(*size)
                for placed in menu.placed:
                    row, control = placed.rect, placed.control
                    self.assertGreaterEqual(control.x, row.x)
                    self.assertLessEqual(control.right, row.right)
                    self.assertGreaterEqual(control.y, row.y)
                    self.assertLessEqual(control.bottom, row.bottom)
                    for part in placed.parts.values():
                        self.assertLessEqual(part.right, control.right)
                self.assertLessEqual(menu.buttons[-1].rect.bottom, size[1])


class ResolutionDropdownTests(unittest.TestCase):
    def test_preset_size_is_not_duplicated_in_options(self):
        menu = OptionsMenu(fake_game(1920, 1080))

        self.assertEqual(menu._resolution_options(), list(OptionsMenu.RESOLUTIONS))

    def test_maximized_window_size_is_listed_first(self):
        menu = OptionsMenu(fake_game(1912, 1013))

        options = menu._resolution_options()

        self.assertEqual(options[0], (1912, 1013))
        self.assertEqual(options[1:], list(OptionsMenu.RESOLUTIONS))

    def test_dropdown_sits_below_resolution_row_and_stays_on_screen(self):
        for size in ((640, 480), (800, 600), (1280, 720), (1600, 900), (1912, 1013)):
            for extra in ((), ((1234, 777),)):
                with self.subTest(size=size, extra=extra):
                    game = fake_game(*size)
                    menu = OptionsMenu(game)
                    options = [*extra, *OptionsMenu.RESOLUTIONS]
                    row = menu._build_rows()[OptionsMenu.RESOLUTION_ROW].control

                    buttons = menu._resolution_buttons(options, 0)

                    self.assertEqual(len(buttons), len(options))
                    self.assertEqual(buttons[0].rect.x, row.x)
                    self.assertEqual(buttons[0].rect.width, row.width)
                    self.assertGreaterEqual(buttons[0].rect.y, row.bottom)
                    self.assertLessEqual(buttons[-1].rect.bottom, game.DISPLAY_H)
                    self.assertEqual(buttons[0].label, f"{options[0][0]} × {options[0][1]}")

    def test_keyboard_selects_highlighted_resolution(self):
        game = fake_game(1280, 720)
        menu = scripted_menu(game, {"DOWN_KEY": True}, {"DOWN_KEY": True}, {"START_KEY": True})

        # 1280x720 is index 3, so two steps down lands on 1920x1080.
        self.assertEqual(menu._choose_resolution(), (1920, 1080))

    def test_up_wraps_to_last_option(self):
        game = fake_game(640, 480)
        menu = scripted_menu(game, {"UP_KEY": True}, {"START_KEY": True})

        self.assertEqual(menu._choose_resolution(), OptionsMenu.RESOLUTIONS[-1])

    def test_escape_closes_without_choosing(self):
        game = fake_game(1280, 720)
        menu = scripted_menu(game, {"DOWN_KEY": True}, {"BACK_KEY": True})

        self.assertIsNone(menu._choose_resolution())

    def test_click_on_option_chooses_it_and_click_elsewhere_closes(self):
        game = fake_game(1280, 720)
        buttons = OptionsMenu(game)._resolution_buttons(OptionsMenu(game)._resolution_options(), 3)
        target = buttons[1].rect

        menu = scripted_menu(
            game,
            {"mouse_clicked": True, "mouse_position": (target.x + 5, target.y + 5)},
        )
        self.assertEqual(menu._choose_resolution(), OptionsMenu.RESOLUTIONS[1])

        menu = scripted_menu(game, {"mouse_clicked": True, "mouse_position": (2, 2)})
        self.assertIsNone(menu._choose_resolution())

    def test_activating_row_applies_choice_but_arrows_still_cycle(self):
        game = fake_game(1280, 720)
        game.apply_settings = lambda: None
        game.tr = lambda key, **values: key
        menu = OptionsMenu(game)
        menu.selected = OptionsMenu.RESOLUTION_ROW

        menu._edit(1)
        self.assertEqual((game.settings.width, game.settings.height), (1600, 900))
        menu._edit(-1)
        self.assertEqual((game.settings.width, game.settings.height), (1280, 720))

        menu._choose_resolution = lambda: (800, 600)
        menu._edit(1, activate=True)
        self.assertEqual((game.settings.width, game.settings.height), (800, 600))

        menu._choose_resolution = lambda: None
        menu._edit(1, activate=True)
        self.assertEqual((game.settings.width, game.settings.height), (800, 600))

    def test_every_preset_is_a_valid_setting(self):
        for width, height in OptionsMenu.RESOLUTIONS:
            AppSettings(width=width, height=height).validate()


if __name__ == "__main__":
    unittest.main()
