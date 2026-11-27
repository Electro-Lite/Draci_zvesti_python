import unittest
from types import SimpleNamespace

from py_game.menu.options_menu import OptionsMenu
from py_game.settings import AppSettings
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
                    row = menu._build_rows()[OptionsMenu.RESOLUTION_ROW].rect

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
