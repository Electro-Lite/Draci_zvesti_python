import json
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from py_game.language import (
    CzechLanguage,
    EnglishLanguage,
    get_language,
    next_language_code,
)
from py_game.menu.lan_menu import LanMenu
from py_game.menu.main_menu import MainMenu
from py_game.settings import AppSettings, SettingsStore
from py_game.theme import PALETTE
from utils.database_utils import DBUtil


def placeholders(text):
    return sorted(re.findall(r"\{(\w+)\}", text))


class LanguageTests(unittest.TestCase):
    def test_czech_inherits_missing_text_from_english(self):
        self.assertEqual(CzechLanguage.settings_language, "Jazyk")
        self.assertEqual(
            CzechLanguage.credits_description,
            "Karetní hra a prostředí pro trénování AI",
        )
        self.assertEqual(CzechLanguage.code, "cs")
        self.assertTrue(issubclass(CzechLanguage, EnglishLanguage))

    def test_unknown_language_falls_back_to_english(self):
        language = get_language("unknown")
        self.assertIsInstance(language, EnglishLanguage)
        self.assertEqual(language.text("main_play"), "Play")

    def test_language_cycle_wraps_in_both_directions(self):
        self.assertEqual(next_language_code("en"), "cs")
        self.assertEqual(next_language_code("cs"), "en")
        self.assertEqual(next_language_code("en", -1), "cs")

    def test_language_setting_round_trips_and_old_files_default_to_english(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            store = SettingsStore(path)
            store.save(AppSettings(language="cs"))
            self.assertEqual(store.load().language, "cs")

            path.write_text(json.dumps({"width": 1024, "height": 768}))
            self.assertEqual(store.load().language, "en")

    def test_main_menu_labels_follow_active_language(self):
        language = CzechLanguage()
        game = SimpleNamespace(
            DISPLAY_W=1280,
            DISPLAY_H=720,
            TEXT_SMALL=16,
            TEXT_NORMAL=24,
            TEXT_LARGE=40,
            palette=SimpleNamespace(muted=(0, 0, 0)),
            tr=language.text,
        )
        self.assertEqual(MainMenu(game)._items()[0], "Hrát")

    def test_deck_editor_and_training_surfaces_have_czech_labels(self):
        language = CzechLanguage()
        expected = {
            "editor_name_deck": "Pojmenovat balíček",
            "editor_inspect": "Prohlédnout vybranou kartu",
            "training_title": "Trénování AI",
            "training_runs_title": "Trénovací běhy",
            "training_failed": "Trénování nebylo dokončeno",
            "evolution_completed_evidence": "DOSTUPNÁ DATA BĚHU",
        }
        for key, text in expected.items():
            with self.subTest(key=key):
                self.assertEqual(language.text(key), text)

    def test_every_english_text_has_a_czech_counterpart(self):
        def texts(language):
            return {
                key for key, value in vars(language).items()
                if isinstance(value, (str, tuple)) and not key.startswith("_") and key not in ("code", "name")
            }

        # The name of the game is the same in both languages.
        self.assertEqual(sorted(texts(EnglishLanguage) - texts(CzechLanguage)), ["main_title"])

    def test_setup_help_exists_for_every_field_and_training_type(self):
        from py_game.menu.training_screens.setup import FIELD_HELP, MISSION_HELP

        for key in (*FIELD_HELP.values(), *MISSION_HELP.values()):
            english, czech = EnglishLanguage().text(key), CzechLanguage().text(key)
            self.assertNotEqual(english, key.replace("_", " ").title(), key)
            self.assertNotEqual(english, czech, key)

    def test_translated_texts_keep_their_placeholders(self):
        for key, english in vars(EnglishLanguage).items():
            czech = vars(CzechLanguage).get(key)
            if isinstance(english, str) and isinstance(czech, str):
                with self.subTest(key=key):
                    self.assertEqual(placeholders(english), placeholders(czech))
        for english, czech in CzechLanguage.messages.items():
            with self.subTest(message=english):
                self.assertEqual(placeholders(english), placeholders(czech))

    def test_translate_handles_messages_templates_and_unknown_text(self):
        czech = CzechLanguage()
        self.assertEqual(czech.translate("Server is full"), "Server je plný")
        self.assertEqual(
            czech.translate("UI training job abc-1 is running"),
            "Trénovací úloha abc-1 spuštěná z aplikace právě běží",
        )
        self.assertEqual(czech.translate("A message nobody listed"), "A message nobody listed")
        self.assertEqual(EnglishLanguage().translate("Server is full"), "Server is full")

    def test_every_card_ability_text_is_translated(self):
        # Failing here after adding a card means its ability still needs a Czech
        # name and rules text in CzechLanguage.messages.
        missing = {
            text
            for card in DBUtil().get_all_cards()
            for text in (str(card.ability.name).strip(), str(card.ability.description).strip())
            if text and text not in CzechLanguage.messages
        }
        self.assertEqual(sorted(missing), [])

    def test_lan_menu_texts_and_network_errors_follow_the_language(self):
        def menu(language):
            game = SimpleNamespace(
                DISPLAY_W=1280, DISPLAY_H=720, TEXT_SMALL=16, TEXT_NORMAL=24, TEXT_LARGE=40,
                palette=PALETTE, settings=AppSettings(player_name="Host"),
                tr=language.text, translate=language.translate,
            )
            with (
                patch("py_game.menu.lan_menu.discover_local_ip", return_value="192.168.1.5"),
                patch.object(DBUtil, "get_all_deck_options", return_value=[("deck-1", "Friendly deck")]),
            ):
                return LanMenu(game)

        czech, english = menu(CzechLanguage()), menu(EnglishLanguage())
        self.assertEqual(czech._rows(), ["Založit LAN hru", "Připojit se k LAN hře", "Zpět"])
        self.assertEqual(english._rows(), ["Host LAN Game", "Join LAN Game", "Back"])
        refused = "Connection refused; verify that the host lobby is open and the port matches"
        czech._set_error(refused)
        english._set_error(refused)
        self.assertTrue(czech.message.startswith("Spojení bylo odmítnuto"))
        self.assertEqual(english.message, refused)


if __name__ == "__main__":
    unittest.main()
