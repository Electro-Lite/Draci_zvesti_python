"""The setup cockpit, pickers and launch review."""

from __future__ import annotations

import math

import pygame as pg

from neat_ai.training_plan import matchup_checkpoints
from py_game.training_service import TrainingKind
from py_game.ui.layout import RectSpec
from py_game.ui.training_cockpit import training_cockpit_layout
from py_game.ui.training_setup import presets_for, training_workload
from py_game.ui.widgets import Button
from py_game.ui.neat_advanced import AdvancedNeatEditor
from py_game.menu.training_screens.shared import COUNTER_KINDS
from py_game.theme import BORDER, BORDER_HAIRLINE, RADIUS_LG, RADIUS_SM


class SetupScreen:
    """Methods for the setup cockpit, pickers and launch review."""

    def _generation_options(self):
        return (
            self.BUILDER_GENERATIONS
            if self.kind in {TrainingKind.DECK_BUILDER, TrainingKind.DECK_POOL_V2}
            else self.PLAYER_GENERATIONS
        )

    def _generation(self):
        try:
            return int(self.cockpit.value("evaluator_generations"))
        except ValueError:
            return 0

    def _preset_options(self):
        return presets_for(self.kind)

    def _preset_label(self):
        return self.cockpit.preset_label

    def _preset_summary(self):
        if self.kind in COUNTER_KINDS:
            return (
                f"{self.cockpit.value('outer_generations')} counter · "
                f"{self._generation()} controller gen"
            )
        if self.kind == TrainingKind.MATCHUP_EVALUATION:
            return f"{self._generation()} gen · {self.cockpit.value('evaluation_games')}/checkpoint"
        return f"{self.cockpit.value('outer_generations')} outer · {self._generation()} inner gen"

    def _apply_preset(self, index=None):
        if index is None:
            index = self.cockpit.draft.preset_index
        self.cockpit.apply_preset(index)

    def _mark_custom_preset(self):
        self.cockpit.apply_preset(None)

    def _request(self):
        validation = self.cockpit.validate()
        if validation.request is None:
            first = next(iter(validation.errors.values()), "Training request is incomplete")
            raise ValueError(first)
        return validation.request

    def _setup_rows(self):
        """Compatibility summary for non-interactive callers and older tooling."""
        validation = self.cockpit.validate()
        rows = [
            ("Back", "back"),
            ("Run library", "runs"),
            ("Training guide & recommended use", "about"),
            (f"Mission: {self._mission_label(self.kind)}", "mission"),
            (f"Preset: {self._preset_label()}", "preset"),
        ]
        for key in self.cockpit.field_keys:
            value = self.cockpit.value(key)
            if key in {"deck_id", "opponent_deck_id"}:
                value = self._deck_label(value)
            rows.append((f"{key}: {value}", key))
        rows.append(("Review and launch", "launch" if validation.valid else "invalid"))
        return rows

    def _deck_label(self, deck_id: str | None) -> str:
        if not deck_id:
            return "No decks available"
        return next(
            (
                name
                for current_id, name in getattr(self, "deck_options", ())
                if current_id == deck_id
            ),
            deck_id,
        )

    def _rows(self):
        return self._setup_rows() if self.view == "setup" else self._run_rows()

    @staticmethod
    def _cycle(index, count, direction):
        return (index + direction) % count if count else 0

    def _edit_setup_value(self, key, direction):
        aliases = {
            "deck": "deck_id",
            "opponent_deck": "opponent_deck_id",
            "generations": "evaluator_generations",
            "evaluation": "evaluation_games",
            "outer": "outer_generations",
            "matches": "matches_per_genome",
            "holdout": "holdout_seed_pairs",
        }
        key = aliases.get(key, key)
        if key in {"deck_id", "opponent_deck_id"}:
            self.cockpit.cycle_deck(key, direction)
        elif key in self.cockpit.field_keys and key not in {"run_label", "banned_card_ids"}:
            self.cockpit.step_integer(key, direction)

    def _setup_field_label(self, key):
        if key == "workers":
            return self.tr("training_evaluator_workers") if self.kind in {TrainingKind.DECK_BUILDER, TrainingKind.DECK_POOL_V2} else self.tr("training_workers")
        if key == "outer_generations" and self.kind in COUNTER_KINDS:
            return self.tr("training_counter_generations")
        if key == "evaluator_generations" and self.kind not in {TrainingKind.DECK_BUILDER, TrainingKind.DECK_POOL_V2}:
            return self.tr("training_controller_generations")
        if key == "evaluation_games" and self.kind in COUNTER_KINDS:
            return self.tr("training_games_counter")
        if key == "deck_id":
            return self.tr("training_deck") if self.kind in COUNTER_KINDS else "Deck A"
        if key == "opponent_deck_id":
            return "Deck B"
        if key == "max_card_power":
            return self.tr("training_max_card_level")
        if key == "banned_card_ids":
            return self.tr("training_banned_cards")
        return {
            "run_label": self.tr("training_run_label"),
            "deck_id": "Player deck",
            "opponent_deck_id": "Opponent deck",
            "seeds": "Seed set",
            "outer_generations": self.tr("training_outer_generations"),
            "evaluator_generations": self.tr("training_inner_generations"),
            "matches_per_genome": self.tr("training_rivals_per_generation"),
            "workers": self.tr("training_evaluator_workers"),
            "holdout_seed_pairs": self.tr("training_validation_seed_pairs"),
            "evaluation_games": "Games / checkpoint",
        }.get(key, key.replace("_", " ").title())

    def _setup_focus_order(self):
        fields = list(self.cockpit.field_keys)
        return [
            "mission_counter",
            "mission_counter_v2",
            "mission_matchup",
            "mission_builder",
            "mission_pool_v2",
            "preset_0",
            "preset_1",
            "preset_2",
            "preset_3",
            *fields,
            "advanced",
            "about",
            "runs",
            "back",
            "launch",
        ]

    def _current_setup_layout(self):
        self.setup_layout = training_cockpit_layout(
            self.game.layout,
            self.kind,
            scroll=self.setup_scroll,
        )
        self.setup_scroll = min(self.setup_scroll, self.setup_layout.max_scroll)
        return self.setup_layout

    def _setup_control_visible(self, rect):
        layout = self.setup_layout
        if layout.mode == "wide" or rect == layout.controls.get("launch"):
            return True
        return rect.bottom > layout.viewport.y and rect.y < layout.viewport.bottom

    def _ensure_setup_focus_visible(self):
        layout = self._current_setup_layout()
        if layout.mode == "wide":
            return
        rect = layout.controls.get(self.setup_focus_key)
        if rect is None or self.setup_focus_key == "launch":
            return
        if rect.y < layout.viewport.y + 4:
            self.setup_scroll = max(0, self.setup_scroll - (layout.viewport.y + 4 - rect.y))
        elif rect.bottom > layout.viewport.bottom - 4:
            self.setup_scroll = min(
                layout.max_scroll,
                self.setup_scroll + rect.bottom - (layout.viewport.bottom - 4),
            )

    def _move_setup_focus(self, direction):
        order = [key for key in self._setup_focus_order() if key in self.setup_layout.controls]
        try:
            index = order.index(self.setup_focus_key)
        except ValueError:
            index = 0
        self.setup_focus_key = order[(index + direction) % len(order)]
        self._ensure_setup_focus_visible()

    def _begin_setup_edit(self, key):
        self.setup_edit_key = key
        self.setup_edit_original = self.cockpit.value(key)
        self.setup_edit_original_preset = self.cockpit.draft.preset_index
        self.setup_edit_original_auto_label = self.cockpit.draft.auto_run_label
        self.setup_focus_key = key

    def _finish_setup_edit(self, *, cancel=False, move=0):
        key = self.setup_edit_key
        if key is None:
            return True
        if cancel:
            self.cockpit.set_value(key, self.setup_edit_original, user_edit=False)
            self.cockpit.draft.preset_index = self.setup_edit_original_preset
            self.cockpit.draft.auto_run_label = self.setup_edit_original_auto_label
        elif key in self.cockpit.validate().errors:
            self.message = self.cockpit.validate().errors[key]
            self.message_color = self.game.palette.danger
            return False
        self.setup_edit_key = None
        self.setup_edit_original = ""
        self.setup_edit_original_preset = None
        self.setup_edit_original_auto_label = False
        if move:
            self._move_setup_focus(move)
        return True

    def _open_setup_picker(self, key):
        if key == "banned_card_ids":
            self.setup_picker_key = key
            self.setup_picker_index = 0
            self.setup_picker_page = 0
            return
        if not self.deck_ids:
            self.message = "Create a deck before configuring player training"
            self.message_color = self.game.palette.danger
            return
        self.setup_picker_key = key
        try:
            self.setup_picker_index = self.deck_ids.index(self.cockpit.value(key))
        except ValueError:
            self.setup_picker_index = 0
        self.setup_picker_page = self.setup_picker_index // self._picker_page_size()

    def _activate_setup_control(self, key):
        self.setup_focus_key = key
        if key == "mission_counter":
            self.cockpit.switch(TrainingKind.PLAYER_DECK)
            self.setup_scroll = 0
        elif key == "mission_counter_v2":
            self.cockpit.switch(TrainingKind.COUNTER_V2)
            self.setup_scroll = 0
        elif key == "mission_matchup":
            self.cockpit.switch(TrainingKind.MATCHUP_EVALUATION)
            self.setup_scroll = 0
        elif key == "mission_builder":
            self.cockpit.switch(TrainingKind.DECK_BUILDER)
            self.setup_scroll = 0
        elif key == "mission_pool_v2":
            self.cockpit.switch(TrainingKind.DECK_POOL_V2)
            self.setup_scroll = 0
        elif key.startswith("preset_"):
            index = int(key.rsplit("_", 1)[1])
            self.cockpit.apply_preset(index if index < 3 else None)
        elif key in {"deck_id", "opponent_deck_id", "banned_card_ids"}:
            self._open_setup_picker(key)
        elif key == "max_card_power":
            self.cockpit.step_integer(key, 1)
        elif key in self.cockpit.field_keys:
            self._begin_setup_edit(key)
        elif key == "about":
            self.view = "about"
            self.about_page = 0
        elif key == "advanced":
            self.advanced_editor = AdvancedNeatEditor(
                self.kind,
                self.advanced_overrides.get(self.kind, {}),
            )
            self.advanced_dialog = None
            self.advanced_message = ""
            self.view = "advanced"
        elif key == "runs":
            self.view = "runs"
            self.selected = 0
            self.run_page = 0
            self.run_selected = 0
            self.run_search.focused = False
            self._refresh_runs(force=True)
        elif key == "back":
            self._return()
        elif key == "launch":
            self._launch()

    def _handle_setup_editor(self):
        key = self.setup_edit_key
        for event in self.game.events:
            if event.type != pg.KEYDOWN:
                continue
            if event.key == pg.K_ESCAPE:
                self.game.BACK_KEY = False
                self._finish_setup_edit(cancel=True)
                return True
            if event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                self.game.START_KEY = False
                self._finish_setup_edit()
                return True
            if event.key == pg.K_TAB:
                direction = -1 if event.mod & pg.KMOD_SHIFT else 1
                if self._finish_setup_edit(move=direction):
                    self.game.START_KEY = False
                return True
            value = self.cockpit.value(key)
            if event.key == pg.K_BACKSPACE:
                self.game.BACK_KEY = False
                self.cockpit.set_value(key, value[:-1])
                return True
            if event.unicode and event.unicode.isprintable() and len(value) < 160:
                self.cockpit.set_value(key, value + event.unicode)
                self.game.START_KEY = False
                return True
        if self.game.mouse_clicked:
            rect = self.setup_layout.controls.get(key)
            if rect is None or not rect.contains(self.game.mouse_position):
                self._finish_setup_edit()
            return True
        return True

    def _picker_page_size(self, panel=None):
        panel = panel or self.game.layout.centered_panel(0.62, 0.72, max_width=760)
        row_height = max(38, min(48, self.game.layout.target_height))
        return max(1, min(8, (panel.height - 150) // (row_height + 4)))

    def _picker_page_count(self, page_size=None):
        page_size = page_size or self._picker_page_size()
        return max(1, math.ceil(len(self._picker_items()) / page_size))

    def _picker_items(self):
        if getattr(self, "setup_picker_key", None) == "banned_card_ids":
            return tuple(
                (
                    str(card.id),
                    f"{card.name} · "
                    f"{getattr(getattr(card, 'color', None), 'name', 'COLOR')} · "
                    f"{getattr(getattr(card, 'power', None), 'name', 'LEVEL')}",
                )
                for card in getattr(self, "training_cards", ())
            )
        return tuple((deck_id, self._deck_label(deck_id)) for deck_id in self.deck_ids)

    def _banned_card_ids(self):
        return {
            value.strip()
            for value in self.cockpit.draft.banned_card_ids.split(",")
            if value.strip()
        }

    def _toggle_banned_card(self, card_id):
        banned = self._banned_card_ids()
        if card_id in banned:
            banned.remove(card_id)
        else:
            banned.add(card_id)
        ordered = [str(card.id) for card in self.training_cards if str(card.id) in banned]
        self.cockpit.set_value("banned_card_ids", ",".join(ordered), user_edit=False)

    def _sync_picker_page_to_selection(self):
        page_size = self._picker_page_size()
        self.setup_picker_page = min(
            self._picker_page_count(page_size) - 1,
            max(0, self.setup_picker_index // page_size),
        )

    def _change_picker_page(self, direction):
        page_size = self._picker_page_size()
        page_count = self._picker_page_count(page_size)
        new_page = max(0, min(page_count - 1, self.setup_picker_page + direction))
        if new_page == self.setup_picker_page:
            return
        row_on_page = self.setup_picker_index % page_size
        self.setup_picker_page = new_page
        self.setup_picker_index = min(
            len(self._picker_items()) - 1,
            new_page * page_size + row_on_page,
        )

    def _picker_pagination_rects(self, panel):
        gap = self.game.layout.gap
        height = max(34, min(42, self.game.layout.target_height))
        width = min(150, (panel.width - gap * 4) // 3)
        y = panel.bottom - gap - height
        return (
            RectSpec(panel.x + gap, y, width, height),
            RectSpec(panel.right - gap - width, y, width, height),
        )

    def _picker_panel(self):
        panel = self.game.layout.centered_panel(0.62, 0.72, max_width=760)
        row_height = max(38, min(48, self.game.layout.target_height))
        visible_count = self._picker_page_size(panel)
        page_count = self._picker_page_count(visible_count)
        self.setup_picker_page = max(0, min(self.setup_picker_page, page_count - 1))
        start = self.setup_picker_page * visible_count
        rows = []
        for offset, (item_id, item_name) in enumerate(self._picker_items()[start : start + visible_count]):
            rows.append(
                (
                    start + offset,
                    item_id,
                    item_name,
                    RectSpec(
                        panel.x + self.game.layout.gap,
                        panel.y + 62 + offset * (row_height + 4),
                        panel.width - self.game.layout.gap * 2,
                        row_height,
                    ),
                )
            )
        return panel, rows

    def _handle_setup_picker(self):
        if self.game.BACK_KEY:
            self.setup_picker_key = None
            self.game.BACK_KEY = False
            return
        if self.game.LEFT_KEY:
            self._change_picker_page(-1)
        elif self.game.RIGHT_KEY:
            self._change_picker_page(1)
        elif self.game.UP_KEY:
            self.setup_picker_index = max(0, self.setup_picker_index - 1)
            self._sync_picker_page_to_selection()
        elif self.game.DOWN_KEY:
            self.setup_picker_index = min(len(self._picker_items()) - 1, self.setup_picker_index + 1)
            self._sync_picker_page_to_selection()
        if self.game.mouse_wheel:
            self._change_picker_page(-1 if self.game.mouse_wheel > 0 else 1)
        if self.game.START_KEY:
            item_id = self._picker_items()[self.setup_picker_index][0]
            if self.setup_picker_key == "banned_card_ids":
                self._toggle_banned_card(item_id)
            else:
                self.cockpit.set_value(
                    self.setup_picker_key,
                    item_id,
                    user_edit=False,
                )
                self.setup_picker_key = None
            self.game.START_KEY = False
            return
        if self.game.mouse_clicked:
            panel, rows = self._picker_panel()
            previous_rect, next_rect = self._picker_pagination_rects(panel)
            if previous_rect.contains(self.game.mouse_position):
                self._change_picker_page(-1)
                return
            if next_rect.contains(self.game.mouse_position):
                self._change_picker_page(1)
                return
            for index, deck_id, _deck_name, rect in rows:
                if rect.contains(self.game.mouse_position):
                    self.setup_picker_index = index
                    if self.setup_picker_key == "banned_card_ids":
                        self._toggle_banned_card(deck_id)
                    else:
                        self.cockpit.set_value(self.setup_picker_key, deck_id, user_edit=False)
                        self.setup_picker_key = None
                    return

    def _review_buttons(self):
        panel = self.game.layout.centered_panel(0.78, 0.84, max_width=980)
        gap = self.game.layout.gap
        height = max(42, min(54, self.game.layout.target_height))
        width = (panel.width - gap * 3) // 2
        y = panel.bottom - gap - height
        return panel, (
            RectSpec(panel.x + gap, y, width, height),
            RectSpec(panel.right - gap - width, y, width, height),
        )

    def _handle_setup_review(self):
        if self.game.BACK_KEY:
            if not self.setup_starting:
                self.setup_review_open = False
                self.setup_review_request = None
            self.game.BACK_KEY = False
            return
        if self.setup_starting:
            return
        if self.game.LEFT_KEY or self.game.RIGHT_KEY:
            self.setup_review_selected = 1 - self.setup_review_selected
        if self.game.mouse_clicked:
            _panel, buttons = self._review_buttons()
            if buttons[0].contains(self.game.mouse_position):
                self.setup_review_open = False
                self.setup_review_request = None
                return
            if buttons[1].contains(self.game.mouse_position):
                self.setup_review_selected = 1
                self._start_training(self.setup_review_request)
                return
        if self.game.START_KEY:
            if self.setup_review_selected == 0:
                self.setup_review_open = False
                self.setup_review_request = None
            else:
                self._start_training(self.setup_review_request)
            self.game.START_KEY = False

    def _check_setup_input(self):
        self._current_setup_layout()
        if self.setup_review_open:
            self._handle_setup_review()
            return
        if self.setup_picker_key is not None:
            self._handle_setup_picker()
            return
        if self.setup_edit_key is not None:
            self._handle_setup_editor()
            return
        if self.game.mouse_wheel and self.setup_layout.mode == "compact":
            self.setup_scroll = max(
                0,
                min(
                    self.setup_layout.max_scroll,
                    self.setup_scroll - self.game.mouse_wheel * 64,
                ),
            )
            self._current_setup_layout()
        for event in self.game.events:
            if event.type == pg.KEYDOWN and event.key == pg.K_TAB:
                self._move_setup_focus(-1 if event.mod & pg.KMOD_SHIFT else 1)
                return
        if self.game.BACK_KEY:
            self._return()
            return
        if self.game.UP_KEY:
            self._move_setup_focus(-1)
        elif self.game.DOWN_KEY:
            self._move_setup_focus(1)
        elif self.game.LEFT_KEY or self.game.RIGHT_KEY:
            direction = 1 if self.game.RIGHT_KEY else -1
            if self.setup_focus_key in {"deck_id", "opponent_deck_id"}:
                self.cockpit.cycle_deck(self.setup_focus_key, direction)
            elif self.setup_focus_key in self.cockpit.field_keys and self.setup_focus_key not in {"run_label", "banned_card_ids"}:
                self.cockpit.step_integer(self.setup_focus_key, direction)
            else:
                self._move_setup_focus(direction)
        if self.game.mouse_clicked:
            for key, rect in self.setup_layout.controls.items():
                if self._setup_control_visible(rect) and rect.contains(self.game.mouse_position):
                    self._activate_setup_control(key)
                    return
        if self.game.START_KEY:
            self._activate_setup_control(self.setup_focus_key)

    def _is_warning(self, accent):
        return accent is not None and tuple(accent) == tuple(self.game.palette.danger)

    def _draw_cockpit_panel(self, rect, *, accent=None):
        # One neutral border for every panel; only a warning keeps a red edge.
        pg_rect = pg.Rect(rect.x, rect.y, rect.width, rect.height)
        pg.draw.rect(self.game.display, self.game.palette.panel, pg_rect, border_radius=RADIUS_LG)
        pg.draw.rect(self.game.display, self.game.palette.border, pg_rect, BORDER_HAIRLINE, border_radius=RADIUS_LG)
        if self._is_warning(accent):
            pg.draw.rect(
                self.game.display,
                accent,
                pg.Rect(rect.x, rect.y, 5, rect.height),
                border_radius=3,
            )

    def _draw_setup_button(self, key, label, *, selected=False, enabled=True, compact=False):
        rect = self.setup_layout.controls.get(key)
        if rect is None or not self._setup_control_visible(rect):
            return
        button = Button(
            key,
            label,
            rect,
            enabled=enabled,
            selected=selected or key == self.setup_focus_key,
            hovered=rect.contains(self.game.mouse_position),
        )
        size = max(11, self.game.layout.font_small - (2 if compact else 0))
        size = self._fitted_text_size(label, size, max(1, rect.width - 12), minimum=7)
        button.draw(self.game.display, pg.font.Font(self.game.font_name, size), self.game.palette)

    def _draw_setup_field(self, key, validation):
        rect = self.setup_layout.controls.get(key)
        if rect is None or not self._setup_control_visible(rect):
            return
        error = validation.errors.get(key)
        focused = key == self.setup_focus_key
        editing = key == self.setup_edit_key
        pg_rect = pg.Rect(rect.x, rect.y, rect.width, rect.height)
        fill = self.game.palette.hover if focused else self.game.palette.panel_alt
        border = self.game.palette.danger if error else self.game.palette.accent if focused else self.game.palette.border
        pg.draw.rect(self.game.display, fill, pg_rect, border_radius=RADIUS_SM)
        pg.draw.rect(self.game.display, border, pg_rect, BORDER, border_radius=RADIUS_SM)
        self.game.draw_text_left(
            self._setup_field_label(key).upper(),
            max(10, self.game.layout.font_small - 4),
            rect.x,
            rect.y - 7,
            self.game.palette.danger if error else self.game.palette.muted,
            rect.width,
        )
        value = self.cockpit.value(key)
        if key in {"deck_id", "opponent_deck_id"}:
            value = self._deck_label(value) + ("  v" if self.deck_ids else "")
        elif key == "max_card_power":
            value = {
                "0": self.tr("card_level_starter"),
                "1": self.tr("card_level_normal"),
                "2": self.tr("card_level_legendary"),
            }.get(value, value)
        elif key == "banned_card_ids":
            count = len(self._banned_card_ids())
            value = (
                self.tr("training_banned_count", count=count)
                if count
                else self.tr("training_no_banned_cards")
            ) + "  v"
        if editing:
            value += " |"
        value_size = max(13, self.game.layout.font_normal - 3)
        if key == "run_label":
            value_size = self._fitted_text_size(
                value,
                value_size,
                max(1, rect.width - 20),
            )
        self.game.draw_text_left(
            value or " ",
            value_size,
            rect.x + 10,
            rect.y + rect.height // 2,
            self.game.palette.text if value else self.game.palette.muted,
            rect.width - 20,
        )
        if error:
            self.game.draw_text_left(
                error,
                max(10, self.game.layout.font_small - 5),
                rect.x,
                rect.bottom + 7,
                self.game.palette.danger,
                rect.width,
            )

    def _summary_rows(self, request):
        if self.kind in COUNTER_KINDS:
            return (
                (
                    self.tr("training_mission").upper(),
                    self._mission_label(self.kind),
                ),
                (self.tr("training_preset").upper(), self._preset_display_label(self.cockpit.preset_label)),
                (self.tr("training_deck_under_test").upper(), self._deck_label(request.deck_id if request else self.cockpit.value("deck_id"))),
                (self.tr("training_counter_evolution").upper(), self.tr("training_generations_value", count=request.outer_generations) if request else self.cockpit.value("outer_generations")),
                (self.tr("training_controller_learning").upper(), self.tr("training_persistent_generations", count=request.evaluator_generations) if request else self.cockpit.value("evaluator_generations")),
                (self.tr("training_validation").upper(), self.tr("training_games_counter_value", count=request.evaluation_games) if request else self.tr("training_games_counter_value", count=self.cockpit.value('evaluation_games'))),
            )
        if self.kind == TrainingKind.MATCHUP_EVALUATION:
            return (
                (self.tr("training_mission").upper(), self._mission_label(self.kind)),
                (self.tr("training_preset").upper(), self._preset_display_label(self.cockpit.preset_label)),
                ("DECK A", self._deck_label(request.deck_id if request else self.cockpit.value("deck_id"))),
                ("DECK B", self._deck_label(request.opponent_deck_id if request else self.cockpit.value("opponent_deck_id"))),
                (self.tr("training_controller_learning").upper(), str(request.evaluator_generations) if request else self.cockpit.value("evaluator_generations")),
                (self.tr("training_checkpoint").upper(), f"{request.evaluation_games} seat-balanced games" if request else self.cockpit.value("evaluation_games")),
            )
        seeds = request.seeds if request else ()
        return (
            (
                self.tr("training_mission").upper(),
                self._mission_label(self.kind),
            ),
            (self.tr("training_preset").upper(), self._preset_display_label(self.cockpit.preset_label)),
            (self.tr("training_seeds").upper(), f"{len(seeds)} independent runs" if seeds else self.tr("training_available")),
            (self.tr("training_evolution").upper(), f"{request.outer_generations} outer / {request.evaluator_generations} inner" if request else self.tr("training_available")),
            (self.tr("training_rivals_per_generation").upper(), f"{request.matches_per_genome}" if request else self.cockpit.value("matches_per_genome")),
            (self.tr("training_validation_pairs").upper(), f"{request.holdout_seed_pairs}" if request else self.cockpit.value("holdout_seed_pairs")),
        )

    def _draw_cockpit_header(self, layout):
        title = self.tr("training_title")
        self.game.draw_text(
            title,
            self.game.layout.font_large,
            layout.header.x + layout.header.width // 2,
            layout.header.y + layout.header.height // 2,
            self.game.palette.text,
            heading=True,
            max_width=layout.header.width,
        )

    def _draw_cockpit_rail(self, layout):
        rail = layout.panels["rail"]
        self._draw_cockpit_panel(rail, accent=(109, 169, 223))
        self.game.draw_text_left(
            self.tr("training_choose_mission") if layout.mode == "wide" else self.tr("training_mission"),
            max(13, self.game.layout.font_small),
            rail.x + self.game.layout.gap,
            rail.y + 20,
            self.game.palette.text,
            rail.width - self.game.layout.gap * 2,
            heading=True,
        )
        self._draw_setup_button(
            "mission_counter",
            self.tr("mission_counter_v1"),
            selected=self.kind == TrainingKind.PLAYER_DECK,
            compact=layout.mode == "compact",
        )
        self._draw_setup_button(
            "mission_counter_v2",
            self.tr("mission_counter_v2"),
            selected=self.kind == TrainingKind.COUNTER_V2,
            compact=layout.mode == "compact",
        )
        self._draw_setup_button(
            "mission_matchup",
            self.tr("mission_matchup"),
            selected=self.kind == TrainingKind.MATCHUP_EVALUATION,
            compact=layout.mode == "compact",
        )
        self._draw_setup_button(
            "mission_builder",
            self.tr("mission_deck_v1"),
            selected=self.kind == TrainingKind.DECK_BUILDER,
            compact=layout.mode == "compact",
        )
        self._draw_setup_button(
            "mission_pool_v2",
            self.tr("mission_deck_v2"),
            selected=self.kind == TrainingKind.DECK_POOL_V2,
            compact=layout.mode == "compact",
        )
        if layout.mode == "wide":
            self._draw_setup_button(
                "advanced", self.tr("training_neat_config") + " >", compact=True
            )
            self._draw_setup_button("about", self.tr("training_guide") + " >", compact=True)
            self._draw_setup_button("back", "< " + self.tr("training_back_menu"), compact=True)
            self._draw_setup_button("runs", self.tr("training_run_library") + " >", compact=True)

    def _draw_cockpit_config(self, layout, validation):
        panel = layout.panels["config"]
        self._draw_cockpit_panel(panel, accent=self.game.palette.accent)
        x = panel.x + self.game.layout.gap + 8
        config_title = self.tr("training_configure", mission=self._mission_label(self.kind))
        self.game.draw_text_left(
            config_title,
            max(15, self.game.layout.font_normal - 1),
            x,
            panel.y + 21,
            self.game.palette.text,
            panel.width - self.game.layout.gap * 2,
            heading=True,
        )
        if self.kind == TrainingKind.DECK_BUILDER and layout.mode == "wide":
            self.game.draw_text_left(
                "NEAT evolves a deck builder that constructs each candidate.",
                max(10, self.game.layout.font_small - 3),
                x,
                panel.y + 43,
                self.game.palette.muted,
                panel.width - self.game.layout.gap * 2,
            )
        labels = [self._preset_display_label(preset.label) for preset in presets_for(self.kind)] + [self.tr("training_custom")]
        active = self.cockpit.draft.preset_index
        for index, label in enumerate(labels):
            self._draw_setup_button(
                f"preset_{index}",
                label,
                selected=(active == index or (index == 3 and active is None)),
                compact=True,
            )
        for key in self.cockpit.field_keys:
            self._draw_setup_field(key, validation)

    def _draw_read_only_field(self, key, label, value):
        rect = self.setup_layout.controls.get(key)
        if rect is None or not self._setup_control_visible(rect):
            return
        pg_rect = pg.Rect(rect.x, rect.y, rect.width, rect.height)
        pg.draw.rect(self.game.display, self.game.palette.panel_alt, pg_rect, border_radius=RADIUS_SM)
        pg.draw.rect(self.game.display, self.game.palette.border, pg_rect, BORDER_HAIRLINE, border_radius=RADIUS_SM)
        self.game.draw_text_left(label.upper(), max(10, self.game.layout.font_small - 4), rect.x, rect.y - 7, self.game.palette.muted, rect.width)
        self.game.draw_text_left(str(value), max(13, self.game.layout.font_normal - 3), rect.x + 10, rect.y + rect.height // 2, self.game.palette.text, rect.width - 20)

    def _draw_cockpit_evidence(self, layout, validation):
        panel = layout.panels["evidence"]
        self._draw_cockpit_panel(panel, accent=self.game.palette.success)
        x = panel.x + self.game.layout.gap + 8
        title = (
            self.tr("training_persistent")
            if self.kind in COUNTER_KINDS
            else self.tr("training_matchup_checkpoints")
            if self.kind == TrainingKind.MATCHUP_EVALUATION
            else self.tr("training_workload")
        )
        self.game.draw_text_left(title, max(15, self.game.layout.font_normal - 1), x, panel.y + 22, self.game.palette.text, panel.width - 24, heading=True)
        workload = training_workload(validation.request) if validation.request else None
        if self.kind in COUNTER_KINDS:
            if layout.mode == "wide":
                self._draw_setup_field("evaluation_games", validation)
            self._draw_read_only_field(
                "persistence_display",
                self.tr("training_controller_memory"),
                self.tr("training_persists"),
            )
            self._draw_read_only_field(
                "counter_pool",
                self.tr("training_counter_population"),
                (
                    self.tr("training_direct_compositions")
                    if self.kind == TrainingKind.COUNTER_V2
                    else self.tr("training_neat_decks")
                ),
            )
            if workload:
                y = panel.bottom - max(42, self.game.layout.target_height)
                headline = workload.headline
                if headline.startswith("About ") and headline.endswith(" simulated games"):
                    headline = self.tr("training_simulated_games", count=headline[6:-16])
                self.game.draw_text_left(headline, max(12, self.game.layout.font_small - 1), x, y, self.game.palette.accent, panel.width - 30)
        elif self.kind == TrainingKind.MATCHUP_EVALUATION:
            if layout.mode == "wide":
                self._draw_setup_field("evaluation_games", validation)
            checkpoints = " · ".join(map(str, self.cockpit.checkpoints())) or "Pending"
            self._draw_read_only_field("checkpoint_display", "Win-rate checkpoints", checkpoints)
            deck_status = "2 fixed decks selected" if self.deck_ids and not {"deck_id", "opponent_deck_id"} & validation.errors.keys() else "Deck selection incomplete"
            self._draw_read_only_field("deck_status", "Matchup", deck_status)
            if workload:
                y = panel.bottom - max(42, self.game.layout.target_height)
                self.game.draw_text_left(workload.headline, max(12, self.game.layout.font_small - 1), x, y, self.game.palette.accent, panel.width - 30)
        else:
            if workload:
                self.game.draw_text_left(workload.headline, max(15, self.game.layout.font_normal - 1), x, panel.y + 65, self.game.palette.accent, panel.width - 30)
                for index, detail in enumerate(workload.details[:3]):
                    self.game.draw_text_left(detail, max(10, self.game.layout.font_small - 3), x, panel.y + 94 + index * 22, self.game.palette.muted, panel.width - 30)
            else:
                self.game.draw_text_left("Correct the highlighted settings to calculate workload", self.game.layout.font_small, x, panel.y + 68, self.game.palette.danger, panel.width - 30)
        ready = validation.valid and self.setup_edit_key is None
        status = (
            self.tr("training_ready_review")
            if ready
            else "Finish editing to review"
            if validation.valid
            else f"Fix {len(validation.errors)} setting(s)"
        )
        color = self.game.palette.success if ready else self.game.palette.danger
        self.game.draw_text_left(status, max(11, self.game.layout.font_small - 2), x, panel.bottom - 18, color, panel.width - 30)

    def _draw_cockpit_summary(self, layout, validation):
        panel = layout.panels["summary"]
        self._draw_cockpit_panel(panel, accent=self.game.palette.accent)
        x = panel.x + self.game.layout.gap + 8
        self.game.draw_text_left(self.tr("training_run_summary"), max(15, self.game.layout.font_normal - 1), x, panel.y + 22, self.game.palette.text, panel.width - 24, heading=True)
        y = panel.y + 52
        row_gap = max(
            47 if layout.mode == "wide" else 40,
            self.game.layout.font_normal + self.game.layout.font_small + 10,
        )
        for label, value in self._summary_rows(validation.request):
            row_width = panel.width - 24
            shown_value = str(value or self.tr("training_available"))
            label_size = self._fitted_text_size(label, max(9, self.game.layout.font_small - 5), row_width, minimum=6)
            value_size = self._fitted_text_size(shown_value, max(12, self.game.layout.font_normal - 3), row_width, minimum=7)
            self.game.draw_text_left(label, label_size, x, y, self.game.palette.muted, row_width)
            value_offset = max(18, label_size // 2 + value_size // 2 + 2)
            self.game.draw_text_left(shown_value, value_size, x, y + value_offset, self.game.palette.text, row_width)
            y += row_gap
        ready = validation.valid and self.setup_edit_key is None
        status_text = (
            self.tr("training_ready_review_upper")
            if ready
            else "FINISH EDITING"
            if validation.valid
            else f"FIX {len(validation.errors)} SETTINGS"
        )
        status_color = self.game.palette.success if ready else self.game.palette.danger
        status_y = min(panel.bottom - 84, y + 4)
        self.game.draw_text_left(status_text, max(11, self.game.layout.font_small - 2), x, status_y, status_color, panel.width - 24)
        if validation.errors:
            self.game.draw_text_left(next(iter(validation.errors.values())), max(9, self.game.layout.font_small - 5), x, status_y + 20, self.game.palette.muted, panel.width - 24)

    def _draw_cockpit_actions(self, layout, validation):
        if layout.mode == "compact":
            panel = layout.panels.get("actions")
            if panel and panel.bottom > layout.viewport.y and panel.y < layout.viewport.bottom:
                self._draw_cockpit_panel(panel)
                self._draw_setup_button("advanced", "Advanced", compact=True)
                self._draw_setup_button("about", "Guide", compact=True)
                self._draw_setup_button("runs", "Runs", compact=True)
                self._draw_setup_button("back", "Back", compact=True)
        launch_enabled = validation.valid and self.setup_edit_key is None and not self.setup_starting
        label = self.tr("training_starting") if self.setup_starting else self.tr("training_review_launch") + " >"
        self._draw_setup_button("launch", label, selected=False, enabled=launch_enabled)

    def _draw_setup_scrollbar(self, layout):
        if layout.mode != "compact" or not layout.max_scroll:
            return
        track = pg.Rect(layout.viewport.right - 4, layout.viewport.y, 3, layout.viewport.height)
        pg.draw.rect(self.game.display, self.game.palette.disabled, track, border_radius=2)
        content_height = layout.viewport.height + layout.max_scroll
        thumb_height = max(24, layout.viewport.height * layout.viewport.height // content_height)
        travel = layout.viewport.height - thumb_height
        thumb_y = layout.viewport.y + travel * self.setup_scroll // layout.max_scroll
        pg.draw.rect(
            self.game.display,
            self.game.palette.accent,
            pg.Rect(track.x, thumb_y, track.width, thumb_height),
            border_radius=2,
        )

    def draw_training_cockpit(self):
        self.draw_background()
        layout = self._current_setup_layout()
        validation = self.cockpit.validate()
        self._draw_cockpit_header(layout)
        if layout.mode == "compact":
            self.game.display.set_clip(pg.Rect(layout.viewport.x, layout.viewport.y, layout.viewport.width, layout.viewport.height))
        self._draw_cockpit_rail(layout)
        self._draw_cockpit_config(layout, validation)
        self._draw_cockpit_evidence(layout, validation)
        self._draw_cockpit_summary(layout, validation)
        if layout.mode == "compact":
            self._draw_cockpit_actions(layout, validation)
            self.game.display.set_clip(None)
            self._draw_setup_scrollbar(layout)
            launch_enabled = validation.valid and self.setup_edit_key is None and not self.setup_starting
            label = "Starting training…" if self.setup_starting else "Review & launch >"
            self._draw_setup_button("launch", label, selected=False, enabled=launch_enabled)
        else:
            self._draw_cockpit_actions(layout, validation)
        if self.setup_picker_key is not None:
            self._draw_setup_picker()
        if self.setup_review_open:
            self._draw_setup_review()

    def _draw_setup_picker(self):
        shade = pg.Surface((self.game.DISPLAY_W, self.game.DISPLAY_H), pg.SRCALPHA)
        shade.fill((0, 0, 0, 175))
        self.game.display.blit(shade, (0, 0))
        panel, rows = self._picker_panel()
        self._draw_cockpit_panel(panel, accent=self.game.palette.accent)
        title = (
            self.tr("training_select_banned")
            if self.setup_picker_key == "banned_card_ids"
            else "Select Deck B"
            if self.setup_picker_key == "opponent_deck_id"
            else "Select Deck A"
            if self.kind == TrainingKind.MATCHUP_EVALUATION
            else "Select deck"
        )
        self.game.draw_text_left(title, self.game.layout.font_normal, panel.x + self.game.layout.gap, panel.y + 27, self.game.palette.text, panel.width - self.game.layout.gap * 2, heading=True)
        font = pg.font.Font(self.game.font_name, max(12, self.game.layout.font_small))
        banned = self._banned_card_ids()
        for index, _deck_id, deck_name, rect in rows:
            Button(
                str(index),
                ("✓ " if _deck_id in banned else "") + deck_name,
                rect,
                selected=(
                    _deck_id in banned
                    if self.setup_picker_key == "banned_card_ids"
                    else index == self.setup_picker_index
                ),
                hovered=rect.contains(self.game.mouse_position),
            ).draw(self.game.display, font, self.game.palette)
        page_size = self._picker_page_size(panel)
        page_count = self._picker_page_count(page_size)
        previous_rect, next_rect = self._picker_pagination_rects(panel)
        Button(
            "picker_previous",
            "< Previous",
            previous_rect,
            enabled=self.setup_picker_page > 0,
            hovered=previous_rect.contains(self.game.mouse_position),
        ).draw(self.game.display, font, self.game.palette)
        Button(
            "picker_next",
            "Next >",
            next_rect,
            enabled=self.setup_picker_page < page_count - 1,
            hovered=next_rect.contains(self.game.mouse_position),
        ).draw(self.game.display, font, self.game.palette)
        self.game.draw_text(
            (
                f"Page {self.setup_picker_page + 1} / {page_count}  •  "
                f"{len(banned)} {self.tr('training_banned_cards').lower()}  •  Esc: {self.tr('training_done')}"
                if self.setup_picker_key == "banned_card_ids"
                else f"Page {self.setup_picker_page + 1} / {page_count}  •  {len(self.deck_ids)} decks"
            ),
            max(10, self.game.layout.font_small - 2),
            panel.center[0],
            previous_rect.y + previous_rect.height // 2,
            self.game.palette.muted,
        )

    def _review_rows(self, request):
        advanced = sum(
            len(values)
            for values in (request.neat_config_overrides or {}).values()
        )
        advanced_label = f"{advanced} override(s)" if advanced else "Project defaults"
        level_label = {
            0: self.tr("card_level_starter"),
            1: self.tr("card_level_normal"),
            2: self.tr("card_level_legendary"),
        }.get(request.max_card_power, str(request.max_card_power))
        restrictions = f"{level_label} · {len(request.banned_card_ids)} banned"
        if request.kind in COUNTER_KINDS:
            return (
                ("Deck", self._deck_label(request.deck_id)),
                ("Counter generations", request.outer_generations),
                ("Persistent controller generations", request.evaluator_generations),
                ("Workers", request.workers),
                ("Games / counter deck", request.evaluation_games),
                ("Card pool", restrictions),
                (
                    "Counter optimizer",
                    "Direct composition GA v2"
                    if request.kind == TrainingKind.COUNTER_V2
                    else "NEAT deck builder v1",
                ),
                ("NEAT config", advanced_label),
            )
        if request.kind == TrainingKind.MATCHUP_EVALUATION:
            checkpoints = ", ".join(
                map(str, matchup_checkpoints(request.evaluator_generations))
            )
            return (
                ("Deck A", self._deck_label(request.deck_id)),
                ("Deck B", self._deck_label(request.opponent_deck_id)),
                ("Controller generations", request.evaluator_generations),
                ("Workers", request.workers),
                ("Games / checkpoint", request.evaluation_games),
                ("Checkpoints", checkpoints),
                ("NEAT config", advanced_label),
            )
        return (
            ("Seed set", ", ".join(map(str, request.seeds))),
            ("Generations", f"{request.outer_generations} outer · {request.evaluator_generations} inner"),
            ("Rival decks per gen", request.matches_per_genome),
            ("Evaluator workers", request.workers),
            ("Validation seed pairs", request.holdout_seed_pairs),
            ("Card pool", restrictions),
            (
                "Engine",
                "20 unique compositions · direct genetic evolution"
                if request.kind == TrainingKind.DECK_POOL_V2
                else "20 NEAT deck-builder genomes · indirect construction",
            ),
            ("NEAT config", advanced_label),
        )

    def _draw_setup_review(self):
        request = self.setup_review_request
        if request is None:
            return
        shade = pg.Surface((self.game.DISPLAY_W, self.game.DISPLAY_H), pg.SRCALPHA)
        shade.fill((0, 0, 0, 190))
        self.game.display.blit(shade, (0, 0))
        panel, button_rects = self._review_buttons()
        self._draw_cockpit_panel(panel, accent=self.game.palette.accent)
        gap = self.game.layout.gap
        x = panel.x + gap * 2
        width = panel.width - gap * 4
        self.game.draw_text_left("Review training request", self.game.layout.font_large, x, panel.y + gap * 2, self.game.palette.text, width)
        self.game.draw_text_left(f"{request.kind.value} · {request.run_label}", self.game.layout.font_small, x, panel.y + gap * 2 + self.game.layout.font_large, self.game.palette.muted, width)
        y = panel.y + gap * 3 + self.game.layout.font_large + self.game.layout.font_small
        available_bottom = button_rects[0].y - gap * 2
        rows = self._review_rows(request)
        row_height = max(25, min(36, (available_bottom - y - 76) // max(1, len(rows))))
        for label, value in rows:
            self.game.draw_text_left(str(label), max(11, self.game.layout.font_small - 2), x, y, self.game.palette.muted, width // 2)
            self.game.draw_text_left(str(value), max(11, self.game.layout.font_small - 2), x + width // 2, y, self.game.palette.text, width // 2)
            y += row_height
        workload = training_workload(request)
        self.game.draw_text_left(workload.headline, max(13, self.game.layout.font_normal - 2), x, y + 10, self.game.palette.accent, width)
        self.game.draw_text_left("Workload is not wall-clock time. Starting creates one training job and opens Runs.", max(10, self.game.layout.font_small - 3), x, y + 40, self.game.palette.muted, width)
        labels = ("Back to settings", "Starting…" if self.setup_starting else "Start training")
        font = pg.font.Font(self.game.font_name, max(12, self.game.layout.font_normal - 2))
        for index, (label, rect) in enumerate(zip(labels, button_rects)):
            Button(
                str(index),
                label,
                rect,
                enabled=not self.setup_starting,
                selected=index == self.setup_review_selected,
                hovered=rect.contains(self.game.mouse_position),
            ).draw(self.game.display, font, self.game.palette)

    def _activate_setup(self, key):
        if key == "action":
            self._activate_setup_control("back" if self.selected == 0 else "runs")
        elif key == "label":
            self._activate_setup_control("run_label")
        elif key == "kind":
            kinds = (
                TrainingKind.PLAYER_DECK,
                TrainingKind.COUNTER_V2,
                TrainingKind.MATCHUP_EVALUATION,
                TrainingKind.DECK_BUILDER,
                TrainingKind.DECK_POOL_V2,
            )
            target = kinds[(kinds.index(self.kind) + 1) % len(kinds)]
            self._activate_setup_control(
                {
                    TrainingKind.PLAYER_DECK: "mission_counter",
                    TrainingKind.COUNTER_V2: "mission_counter_v2",
                    TrainingKind.MATCHUP_EVALUATION: "mission_matchup",
                    TrainingKind.DECK_BUILDER: "mission_builder",
                    TrainingKind.DECK_POOL_V2: "mission_pool_v2",
                }[target]
            )
        elif key == "preset":
            current = self.cockpit.draft.preset_index
            self.cockpit.apply_preset(0 if current is None else (current + 1) % 3)
        elif key == "workload":
            workload = self.cockpit.workload()
            if workload:
                self.show_lines("Planned workload", (workload.headline, *workload.details))
        else:
            aliases = {
                "deck": "deck_id",
                "opponent_deck": "opponent_deck_id",
                "generations": "evaluator_generations",
                "evaluation": "evaluation_games",
                "outer": "outer_generations",
                "matches": "matches_per_genome",
                "holdout": "holdout_seed_pairs",
            }
            self._activate_setup_control(aliases.get(key, key))
