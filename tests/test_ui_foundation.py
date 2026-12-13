import json
import queue
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pygame as pg

from cards.tools.card_builder_GUI import valid_color_pair
from py_game.settings import AppSettings, SettingsStore
from py_game.menu.lan_menu import LanMenu
from py_game.menu.basic_play_menu import BasicPlayMenu
from py_game.network.lobby import HostLobbyController, LobbyPlayer
from py_game.network.protocol import MessageType, ProtocolMessage
from py_game.network.session import NetworkEvent
from py_game.theme import PALETTE
from py_game.ui.layout import LayoutMetrics, RectSpec
from py_game.ui.training_dashboard import training_dashboard_layout
from py_game.ui.training_cockpit import (
    TrainingCockpitState,
    default_run_label,
    training_cockpit_layout,
)
from py_game.ui.widgets import Button, DragController, TextInput
from py_game.ui.neat_advanced import AdvancedNeatEditor, FIELDS_PER_PAGE
from py_game.training_service import TrainingKind
from utils.database_utils import DBUtil


class CardBuilderValidationTests(unittest.TestCase):
    def test_secondary_color_must_differ_from_primary(self):
        self.assertFalse(valid_color_pair("RED", "RED"))
        self.assertTrue(valid_color_pair("RED", "BLUE"))
        self.assertTrue(valid_color_pair("RED", "None"))


class LayoutTests(unittest.TestCase):
    def test_metrics_scale_and_keep_usable_minimums(self):
        small = LayoutMetrics.from_size(320, 200)
        large = LayoutMetrics.from_size(1920, 1080)

        self.assertEqual((small.width, small.height), (640, 480))
        self.assertGreaterEqual(small.target_height, 42)
        self.assertGreater(large.font_normal, small.font_normal)

    def test_text_metrics_stop_growing_past_the_pixel_tuned_range(self):
        reference = LayoutMetrics.from_size(1600, 900)
        for size in ((1920, 1080), (2560, 1440), (3840, 2160)):
            with self.subTest(size=size):
                self.assertEqual(LayoutMetrics.from_size(*size), LayoutMetrics(
                    width=size[0],
                    height=size[1],
                    scale=reference.scale,
                    margin=reference.margin,
                    gap=reference.gap,
                    font_small=reference.font_small,
                    font_caption=reference.font_caption,
                    font_normal=reference.font_normal,
                    font_large=reference.font_large,
                    target_height=reference.target_height,
                ))
        self.assertLess(
            LayoutMetrics.from_size(1280, 720).font_normal, reference.font_normal
        )

    def test_captions_stay_readable_and_smaller_than_body_text(self):
        for size in ((640, 480), (800, 600), (1280, 720), (1920, 1080), (3840, 2160)):
            with self.subTest(size=size):
                metrics = LayoutMetrics.from_size(*size)
                self.assertGreaterEqual(metrics.font_caption, 12)
                self.assertLess(metrics.font_caption, metrics.font_small + 1)

    def test_window_scale_keeps_growing_for_artwork(self):
        scales = [
            LayoutMetrics.from_size(*size).window_scale
            for size in ((640, 480), (1280, 720), (1920, 1080), (2560, 1440))
        ]
        self.assertEqual(scales, sorted(scales))
        self.assertAlmostEqual(scales[1], 1.0)
        self.assertAlmostEqual(scales[3], LayoutMetrics.MAX_ART_SCALE)
        self.assertGreater(scales[3], LayoutMetrics.from_size(2560, 1440).scale)

    def test_rows_fit_without_overlap(self):
        metrics = LayoutMetrics.from_size(1280, 720)
        area = RectSpec(100, 100, 500, 420)
        rows = metrics.vertical_rows(6, area)

        self.assertEqual(len(rows), 6)
        for previous, current in zip(rows, rows[1:]):
            self.assertLessEqual(previous.bottom, current.y)
        self.assertLessEqual(rows[-1].bottom, area.bottom)

    def test_columns_cover_available_width(self):
        metrics = LayoutMetrics.from_size(1024, 768)
        area = RectSpec(20, 30, 900, 400)
        columns = metrics.columns(area, (1, 2, 1))

        self.assertEqual(columns[0].x, area.x)
        self.assertEqual(columns[-1].right, area.right)
        self.assertLess(columns[0].right, columns[1].x)

    def test_advanced_neat_editor_paginates_every_parameter(self):
        editor = AdvancedNeatEditor(TrainingKind.DECK_BUILDER)

        self.assertEqual(editor.profiles, ("builder", "evaluator"))
        visited = []
        for page in range(editor.page_count):
            editor.page = page
            visited.extend(field.key for field in editor.page_fields)

        self.assertEqual(visited, [field.key for field in editor.fields])
        self.assertLessEqual(len(editor.page_fields), FIELDS_PER_PAGE)

    def test_advanced_neat_editor_keeps_encoding_dimensions_locked(self):
        editor = AdvancedNeatEditor(TrainingKind.MATCHUP_EVALUATION)
        locked = next(field for field in editor.fields if field.option == "num_inputs")

        self.assertFalse(editor.begin_edit(locked.key))
        self.assertEqual(editor.profiles, ("evaluator",))

        counter_v2 = AdvancedNeatEditor(TrainingKind.COUNTER_V2)
        self.assertEqual(counter_v2.profiles, ("evaluator",))

    def test_advanced_neat_editor_allows_empty_text_until_export(self):
        editor = AdvancedNeatEditor(TrainingKind.DECK_BUILDER)
        key = "DefaultReproduction.min_species_size"
        editor.values["builder"][key] = ""

        self.assertEqual(editor.changed_count, 1)
        with self.assertRaisesRegex(ValueError, "cannot be empty"):
            editor.overrides()

    def test_advanced_neat_named_configuration_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "named.json"
            with patch("py_game.ui.neat_advanced.NAMED_CONFIG_PATH", path):
                editor = AdvancedNeatEditor(TrainingKind.PLAYER_DECK)
                editor.values["builder"]["NEAT.pop_size"] = "27"
                editor.save_named("Wide populations")

                restored = AdvancedNeatEditor(TrainingKind.PLAYER_DECK)
                restored.load_named("Wide populations")

        self.assertEqual(restored.values["builder"]["NEAT.pop_size"], "27")

    def test_card_size_respects_height_and_area(self):
        metrics = LayoutMetrics.from_size(800, 600)
        area = RectSpec(20, 20, 760, 150)
        width, height, gap = metrics.card_size(area, 6)

        self.assertLessEqual(height, area.height)
        self.assertLessEqual(width * 6 + gap * 5, area.width)

    def test_training_dashboard_regions_fit_without_overlap_at_supported_sizes(self):
        for size in ((800, 600), (1024, 768), (1280, 720), (1920, 1080)):
            layout = training_dashboard_layout(LayoutMetrics.from_size(*size))
            self.assertLessEqual(layout["tabs"].bottom, layout["content"].y)
            self.assertLessEqual(layout["hero"].right, layout["trail"].x)
            self.assertLessEqual(layout["hero"].bottom, layout["systems"].y)
            self.assertLessEqual(layout["systems"].bottom, layout["footer"].y)
            for key in ("hero", "trail", "systems", "footer"):
                self.assertGreater(layout[key].width, 0)
                self.assertGreater(layout[key].height, 0)

    def test_training_cockpit_uses_wide_columns_and_compact_scrolling(self):
        for size in ((1280, 720), (1600, 900)):
            layout = training_cockpit_layout(
                LayoutMetrics.from_size(*size),
                TrainingKind.PLAYER_DECK,
            )
            self.assertEqual(layout.mode, "wide")
            self.assertLessEqual(layout.panels["rail"].right, layout.panels["config"].x)
            self.assertLessEqual(layout.panels["config"].right, layout.panels["summary"].x)
            self.assertLessEqual(layout.controls["launch"].bottom, layout.panels["summary"].bottom)

        for kind in (TrainingKind.DECK_BUILDER, TrainingKind.DECK_POOL_V2):
            layout = training_cockpit_layout(
                LayoutMetrics.from_size(1280, 720),
                kind,
            )
            self.assertGreater(
                layout.controls["max_card_power"].y,
                layout.controls["workers"].y,
            )
            self.assertLessEqual(
                layout.controls["banned_card_ids"].bottom,
                layout.panels["config"].bottom,
            )

        compact = training_cockpit_layout(
            LayoutMetrics.from_size(640, 480),
            TrainingKind.DECK_BUILDER,
        )
        self.assertEqual(compact.mode, "compact")
        self.assertGreater(compact.max_scroll, 0)
        self.assertGreaterEqual(compact.controls["launch"].y, compact.viewport.bottom)
        scrolled = training_cockpit_layout(
            LayoutMetrics.from_size(640, 480),
            TrainingKind.DECK_BUILDER,
            scroll=compact.max_scroll,
        )
        self.assertLess(scrolled.panels["summary"].y, compact.panels["summary"].y)


class TrainingCockpitStateTests(unittest.TestCase):
    @staticmethod
    def _fixed_run_tokens(state):
        for kind, draft in state.drafts.items():
            draft.run_stamp = "260925-14"
            draft.run_id = "AB12"
            draft.run_label = default_run_label(kind, draft)

    def test_default_run_names_describe_each_mission(self):
        state = TrainingCockpitState(("Blue", "Queen"))
        self._fixed_run_tokens(state)
        self.assertEqual(
            state.value("run_label"),
            "counter-neat_balanced_260925-14_Blue",
        )

        state.switch(TrainingKind.COUNTER_V2)
        self.assertEqual(
            state.value("run_label"),
            "counter-sde_balanced_260925-14_Blue",
        )

        state.switch(TrainingKind.MATCHUP_EVALUATION)
        self.assertEqual(
            state.value("run_label"),
            "matchup_balanced_260925-14_Blue-vs-Queen",
        )

        state.switch(TrainingKind.DECK_BUILDER)
        self.assertEqual(
            state.value("run_label"),
            "deck-evolution-neat_balanced_260925-14",
        )

        state.switch(TrainingKind.DECK_POOL_V2)
        self.assertEqual(
            state.value("run_label"),
            "deck-evolution-sde_balanced_260925-14",
        )

    def test_automatic_run_name_tracks_configuration_until_user_renames_it(self):
        state = TrainingCockpitState(("Blue", "Queen"))
        self._fixed_run_tokens(state)
        state.set_value("deck_id", "Queen")
        state.apply_preset(0)
        self.assertEqual(
            state.value("run_label"),
            "counter-neat_quick_260925-14_Queen",
        )

        state.set_value("run_label", "queen-counter-baseline")
        state.set_value("outer_generations", "9")
        self.assertEqual(state.value("run_label"), "queen-counter-baseline")

    def test_default_run_name_is_bounded_for_long_deck_ids(self):
        deck = "A very long deck identifier that would otherwise overflow the field"
        state = TrainingCockpitState((deck, f"Second {deck}"))
        state.switch(TrainingKind.MATCHUP_EVALUATION)

        self.assertLessEqual(len(state.value("run_label")), 64)
        self.assertTrue(state.value("run_label").startswith("matchup_balanced_"))
        self.assertIn("-vs-", state.value("run_label"))

    def test_mission_drafts_survive_switching_and_preset_edits_become_custom(self):
        state = TrainingCockpitState(("Blue", "Queen"))
        state.set_value("run_label", "controller-study")
        state.set_value("workers", "17")
        self.assertEqual(state.preset_label, "Custom")

        state.switch(TrainingKind.DECK_BUILDER)
        state.set_value("run_label", "builder-study")
        state.set_value("seeds", "400009, 450001, 400009")
        state.switch(TrainingKind.PLAYER_DECK)

        self.assertEqual(state.value("run_label"), "controller-study")
        self.assertEqual(state.value("workers"), "17")
        state.switch(TrainingKind.DECK_BUILDER)
        self.assertEqual(state.value("run_label"), "builder-study")
        self.assertEqual(state.validate().request.seeds, (400009, 450001, 400009))

        state.switch(TrainingKind.DECK_POOL_V2)
        self.assertNotEqual(state.value("run_label"), "builder-study")
        self.assertEqual(state.validate().request.kind, TrainingKind.DECK_POOL_V2)

        state.switch(TrainingKind.COUNTER_V2)
        self.assertEqual(state.validate().request.kind, TrainingKind.COUNTER_V2)
        self.assertNotEqual(state.value("run_label"), "controller-study")

    def test_direct_values_map_exactly_to_matchup_request(self):
        state = TrainingCockpitState(("Blue", "Queen"))
        state.switch(TrainingKind.MATCHUP_EVALUATION)
        values = {
            "run_label": "exact-player",
            "deck_id": "Queen",
            "opponent_deck_id": "Blue",
            "evaluator_generations": "9999",
            "workers": "127",
            "evaluation_games": "99998",
        }
        for key, value in values.items():
            state.set_value(key, value)

        validation = state.validate()

        self.assertTrue(validation.valid)
        self.assertEqual(validation.request.run_label, "exact-player")
        self.assertEqual(validation.request.deck_id, "Queen")
        self.assertEqual(validation.request.opponent_deck_id, "Blue")
        self.assertEqual(validation.request.evaluator_generations, 9999)
        self.assertEqual(validation.request.workers, 127)
        self.assertEqual(validation.request.evaluation_games, 99998)

    def test_counter_request_uses_one_fixed_deck_and_persistent_generations(self):
        state = TrainingCockpitState(("Blue", "Queen"))
        state.set_value("deck_id", "Queen")
        state.set_value("outer_generations", "7")
        state.set_value("evaluator_generations", "41")

        request = state.validate().request

        self.assertEqual(request.deck_id, "Queen")
        self.assertIsNone(request.opponent_deck_id)
        self.assertEqual(request.outer_generations, 7)
        self.assertEqual(request.evaluator_generations, 41)

    def test_deck_generating_missions_preserve_card_pool_restrictions(self):
        state = TrainingCockpitState(("Blue", "Queen"))
        state.set_value("max_card_power", "1")
        state.set_value("banned_card_ids", "Lucisnik_1,Paladin_1", user_edit=False)

        request = state.validate().request

        self.assertEqual(request.max_card_power, 1)
        self.assertEqual(request.banned_card_ids, ("Lucisnik_1", "Paladin_1"))
        state.switch(TrainingKind.MATCHUP_EVALUATION)
        self.assertNotIn("max_card_power", state.field_keys)
        self.assertNotIn("banned_card_ids", state.field_keys)

    def test_builder_validation_keeps_bad_text_visible_and_rejects_odd_matches(self):
        state = TrainingCockpitState(("Blue",))
        state.switch(TrainingKind.DECK_BUILDER)
        state.set_value("seeds", "10, nope, 30")
        state.set_value("matches_per_genome", "3")

        validation = state.validate()

        self.assertEqual(state.value("seeds"), "10, nope, 30")
        self.assertIn("seeds", validation.errors)
        self.assertIn("matches_per_genome", validation.errors)
        self.assertIsNone(validation.request)

    def test_empty_deck_database_disables_player_request(self):
        validation = TrainingCockpitState(()).validate()
        self.assertFalse(validation.valid)
        self.assertIn("deck_id", validation.errors)

        state = TrainingCockpitState(())
        state.switch(TrainingKind.MATCHUP_EVALUATION)
        validation = state.validate()
        self.assertIn("deck_id", validation.errors)
        self.assertIn("opponent_deck_id", validation.errors)


class WidgetTests(unittest.TestCase):
    def test_button_hit_testing_respects_enabled_state(self):
        button = Button("play", "Play", RectSpec(10, 20, 100, 50))
        self.assertTrue(button.hit_test((20, 30)))
        button.enabled = False
        self.assertFalse(button.hit_test((20, 30)))

    def test_button_label_never_draws_outside_its_rectangle(self):
        pg.font.init()
        font = pg.font.Font(None, 46)
        rect = RectSpec(40, 30, 90, 40)
        backdrop = (1, 2, 3)
        for label in ("< Back", "A label that is far too wide for this button"):
            with self.subTest(label=label):
                surface = pg.Surface((200, 100))
                surface.fill(backdrop)

                Button("b", label, rect).draw(surface, font, PALETTE)

                outside = [
                    (x, y)
                    for x in range(200)
                    for y in range(100)
                    if not rect.contains((x, y)) and tuple(surface.get_at((x, y)))[:3] != backdrop
                ]
                self.assertEqual(outside, [])

    def test_left_text_shrinks_before_it_is_truncated(self):
        from py_game.game import Game

        pg.font.init()
        rendered = []

        class RecordingFont(pg.font.Font):
            def render(self, text, *args, **kwargs):
                rendered.append(text)
                return super().render(text, *args, **kwargs)

        fake = Game.__new__(Game)  # no window needed to measure text
        fake.font_name = fake.heading_font_name = pg.font.get_default_font()
        fake.display = pg.Surface((600, 60), pg.SRCALPHA)
        fake.WHITE = (255, 255, 255)
        text = "Persists across all counters"
        natural = pg.font.Font(fake.font_name, 30).size(text)[0]

        def draw(max_width):
            rendered.clear()
            fake.display.fill((0, 0, 0, 0))
            with patch("pygame.font.Font", RecordingFont):
                fake.draw_text_left(text, 30, 10, 30, max_width=max_width)
            return fake.display.get_bounding_rect().right - 10

        # Slightly too wide: shrinks and stays whole instead of ending in "...".
        width = int(natural * 0.8)
        self.assertLessEqual(draw(width), width)
        self.assertEqual(rendered, [text])
        # Far too wide: still never drawn past max_width, and truncated.
        width = int(natural * 0.3)
        self.assertLessEqual(draw(width), width)
        self.assertTrue(rendered[0].endswith("..."))

    def test_bundled_fonts_exist_and_cover_czech_and_ui_symbols(self):
        from py_game.theme import BODY_FONT_FILE, HEADING_FONT_FILE, bundled_font

        pg.font.init()
        czech = "ěščřžýáíéúůďťňóĚŠČŘŽÝÁÍÉÚŮĎŤŇÓ"
        symbols = "×·…•–—"
        for filename, extra in ((BODY_FONT_FILE, "→▲▼✓■"), (HEADING_FONT_FILE, "")):
            with self.subTest(font=filename):
                path = bundled_font(filename)
                self.assertIsNotNone(path)
                font = pg.font.Font(path, 32)
                missing_glyph = font.render("\ue000", False, (255, 255, 255))
                for char in czech + symbols + extra:
                    rendered = font.render(char, False, (255, 255, 255))
                    self.assertNotEqual(
                        pg.image.tobytes(rendered, "RGBA"),
                        pg.image.tobytes(missing_glyph, "RGBA"),
                        f"{filename} has no glyph for {char!r}",
                    )

    def test_double_click_needs_the_same_item_within_the_time_limit(self):
        from py_game.menu.training_menu import TrainingMenu

        menu = TrainingMenu.__new__(TrainingMenu)
        menu._last_click = (None, 0)
        with patch("pygame.time.get_ticks", side_effect=[1000, 1200, 2000, 2100, 2200, 2300]):
            self.assertFalse(menu._is_double_click("run:1"))   # first click
            self.assertTrue(menu._is_double_click("run:1"))    # repeated within 400 ms
            self.assertFalse(menu._is_double_click("run:1"))   # a third click starts over
            self.assertFalse(menu._is_double_click("run:2"))   # different item
            self.assertFalse(menu._is_double_click("run:1"))   # back to run 1, no repeat
            self.assertFalse(menu._is_double_click("run:2"))

    def test_missing_font_file_falls_back_to_none(self):
        from py_game.theme import bundled_font

        self.assertIsNone(bundled_font("does-not-exist.ttf"))

    def test_headings_use_the_heading_font(self):
        from py_game.game import Game

        pg.font.init()
        rendered = []

        class RecordingFont(pg.font.Font):
            def __init__(self, name, size):
                rendered.append(name)
                super().__init__(name, size)

        game = Game.__new__(Game)
        game.font_name = pg.font.get_default_font()
        game.heading_font_name = "py_game/fonts/EBGaramond-SemiBold.ttf"
        game.display = pg.Surface((300, 60))
        game.WHITE = (255, 255, 255)
        with patch("pygame.font.Font", RecordingFont):
            game.draw_text("Title", 30, 150, 30, heading=True)
            game.draw_text("Body", 30, 150, 30)
        self.assertEqual(rendered, [game.heading_font_name, game.font_name])

    def test_button_label_is_only_resized_when_it_overflows(self):
        pg.font.init()
        font = pg.font.Font(None, 20)
        surface = pg.Surface((300, 60))

        with patch("py_game.ui.widgets.pg.transform.smoothscale", wraps=pg.transform.smoothscale) as scaler:
            Button("ok", "OK", RectSpec(0, 0, 100, 40)).draw(surface, font, PALETTE)
            self.assertEqual(scaler.call_count, 0)

            Button("long", "A label far too wide for the box", RectSpec(0, 0, 60, 40)).draw(surface, font, PALETTE)
            self.assertEqual(scaler.call_count, 1)

    def test_drag_requires_threshold_and_valid_target(self):
        drag = DragController(threshold=8)
        drag.begin("card:1", (10, 10), {"slot:2"})
        self.assertFalse(drag.move((14, 13)))
        self.assertTrue(drag.move((20, 10)))
        self.assertIsNone(drag.release("slot:1"))

        drag.begin("card:1", (10, 10), {"slot:2"})
        drag.move((20, 10))
        self.assertEqual(drag.release("slot:2"), ("card:1", "slot:2"))
        self.assertFalse(drag.dragging)

    def test_text_input_filters_and_edits(self):
        field = TextInput(max_length=3, validator=str.isdigit, focused=True)
        digit = SimpleNamespace(type=pg.KEYDOWN, key=pg.K_1, unicode="1")
        letter = SimpleNamespace(type=pg.KEYDOWN, key=pg.K_a, unicode="a")
        backspace = SimpleNamespace(type=pg.KEYDOWN, key=pg.K_BACKSPACE, unicode="")

        self.assertTrue(field.handle_event(digit))
        self.assertTrue(field.handle_event(letter))
        self.assertEqual(field.value, "1")
        field.handle_event(backspace)
        self.assertEqual(field.value, "")


class SettingsTests(unittest.TestCase):
    def test_settings_round_trip_and_ignore_unknown_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            store = SettingsStore(path)
            expected = AppSettings(width=1024, height=768, player_name="Lan Hero")
            store.save(expected)
            raw = json.loads(path.read_text())
            raw["future_setting"] = True
            path.write_text(json.dumps(raw))

            actual = store.load()

        self.assertEqual(actual.width, 1024)
        self.assertEqual(actual.player_name, "Lan Hero")

    def test_invalid_settings_fall_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text('{"lan_port": 2}')
            loaded = SettingsStore(path).load()
        self.assertEqual(loaded.lan_port, AppSettings().lan_port)

    def test_malformed_setting_types_fall_back_without_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text('{"player_name": 42, "fullscreen": "yes"}')
            loaded = SettingsStore(path).load()
        self.assertEqual(loaded, AppSettings())

    def test_validation_rejects_invalid_values(self):
        with self.assertRaisesRegex(ValueError, "LAN port"):
            AppSettings(lan_port=80).validate()


class LanMenuStateTests(unittest.TestCase):
    def _game(self):
        return SimpleNamespace(
            DISPLAY_W=1280,
            DISPLAY_H=720,
            TEXT_SMALL=16,
            TEXT_NORMAL=22,
            TEXT_LARGE=36,
            WHITE=PALETTE.text,
            palette=PALETTE,
            settings=AppSettings(player_name="Host"),
            settings_store=SimpleNamespace(save=lambda _settings: None),
        )

    def _menu(self):
        with (
            patch("py_game.menu.lan_menu.discover_local_ip", return_value="192.168.1.5"),
            patch.object(
                DBUtil,
                "get_all_deck_options",
                return_value=[("deck-1", "Friendly deck")],
            ),
        ):
            return LanMenu(self._game())

    def test_host_waiting_and_ready_rows_expose_address_and_readiness(self):
        menu = self._menu()
        menu.mode = "host_lobby"
        menu.host = SimpleNamespace(port=47777)
        menu.lobby = HostLobbyController("Host", lambda _deck: True)

        waiting = menu._rows()
        self.assertIn("Friendly deck", waiting[0])
        self.assertNotIn("deck-1", waiting[0])
        self.assertIn("192.168.1.5:47777", waiting[2])
        self.assertIn("Waiting for player", waiting[3])
        self.assertFalse(menu._enabled()[4])

        menu.lobby.select_host_deck("deck-1")
        menu.lobby.set_host_ready(True)
        menu.lobby.state.guest = LobbyPlayer("Guest", "deck-1", True)
        menu.lobby._update_status()
        ready = menu._rows()
        self.assertIn("Guest — Ready", ready[3])
        self.assertTrue(menu._enabled()[4])

    def test_join_connection_and_error_states_have_usable_escape_actions(self):
        menu = self._menu()
        menu.mode = "join_setup"
        self.assertEqual(menu._rows()[-1], "Back")
        menu.mode = "connecting"
        self.assertEqual(menu._rows(), ["Connecting…", "Cancel"])
        self.assertEqual(menu._enabled(), [False, True])
        menu._set_error("Connection timed out")
        self.assertEqual(menu.message, "Connection timed out")
        self.assertEqual(menu.message_color, PALETTE.danger)

    def test_start_match_preserves_events_from_the_same_network_poll(self):
        menu = self._menu()
        start = NetworkEvent(
            "message",
            ProtocolMessage(
                type=MessageType.START_MATCH.value,
                sequence=1,
                payload={"match_id": "match-1"},
            ),
        )
        snapshot = NetworkEvent(
            "message",
            ProtocolMessage(
                type=MessageType.STATE_SNAPSHOT.value,
                sequence=2,
                payload={"status": "playing"},
            ),
        )

        class BatchedClient:
            def __init__(self):
                self.events = queue.Queue()
                self.peer = object()
                self._first = True

            def poll(self):
                if self._first:
                    self._first = False
                    return [start, snapshot]
                pending = []
                while not self.events.empty():
                    pending.append(self.events.get_nowait())
                return pending

        client = BatchedClient()
        seen = []
        menu.client = client
        menu.game.lan_client_game_loop = lambda active, _payload: seen.extend(
            active.poll()
        )

        menu._poll_network()

        self.assertEqual(seen, [snapshot])


class NavigationStateTests(unittest.TestCase):
    def test_local_match_returns_to_setup_with_selections_preserved(self):
        game = SimpleNamespace(
            DISPLAY_W=1280,
            DISPLAY_H=720,
            TEXT_SMALL=16,
            TEXT_NORMAL=22,
            TEXT_LARGE=36,
            WHITE=PALETTE.text,
            running=True,
            game_loop=Mock(),
        )
        menu = BasicPlayMenu(game)
        menu.p1_deck_id = "Starter Blue_1"
        menu.p2_deck_id = "Killer Queen_1"

        menu._start_match()

        game.game_loop.assert_called_once_with()
        self.assertIs(game.curr_menu, menu)
        self.assertTrue(menu.run_display)
        self.assertEqual(menu.p1_deck_id, "Starter Blue_1")
        self.assertEqual(menu.p2_deck_id, "Killer Queen_1")


if __name__ == "__main__":
    unittest.main()
