"""The advanced NEAT configuration dialog."""

from __future__ import annotations

import math

import pygame as pg

from neat_ai.config_profiles import PROFILE_LABELS, validate_overrides
from py_game.ui.layout import RectSpec
from py_game.ui.widgets import Button
from py_game.ui.neat_advanced import FIELDS_PER_PAGE
from py_game.theme import BORDER, BORDER_HAIRLINE, RADIUS_SM


class AdvancedConfigScreen:
    """Methods for the advanced NEAT configuration dialog."""

    def _prepare_advanced_layout(self):
        editor = self.advanced_editor
        metrics = self.game.layout
        margin = metrics.margin
        header_bottom = margin + metrics.font_large + metrics.font_small + metrics.gap * 3
        footer_height = max(44, metrics.target_height)
        group_height = max(38, min(48, metrics.target_height))
        panel = RectSpec(
            margin,
            header_bottom,
            self.game.DISPLAY_W - margin * 2,
            self.game.DISPLAY_H - header_bottom - margin,
        )
        group_y = panel.y + metrics.gap
        group_width = min(280, (panel.width - metrics.gap * 3) // max(1, len(editor.profiles)))
        buttons = [
            Button(
                f"profile:{index}",
                label,
                RectSpec(
                    panel.x + metrics.gap + index * (group_width + metrics.gap),
                    group_y,
                    group_width,
                    group_height,
                ),
                selected=index == editor.profile_index,
            )
            for index, label in enumerate(
                self.tr("training_deck_builder")
                if PROFILE_LABELS[profile] == "Deck builder"
                else self.tr("training_controller_evaluator")
                if PROFILE_LABELS[profile] == "Controller / evaluator"
                else PROFILE_LABELS[profile]
                for profile in editor.profiles
            )
        ]
        field_top = group_y + group_height + metrics.gap
        footer_y = panel.bottom - footer_height
        field_height = max(28, (footer_y - field_top - metrics.gap) // FIELDS_PER_PAGE)
        self.advanced_field_rects = []
        for index, field in enumerate(editor.page_fields):
            rect = RectSpec(
                panel.x + metrics.gap,
                field_top + index * field_height,
                panel.width - metrics.gap * 2,
                max(26, field_height - 4),
            )
            self.advanced_field_rects.append((field, rect))

        footer = RectSpec(panel.x + metrics.gap, footer_y, panel.width - metrics.gap * 2, footer_height)
        columns = metrics.columns(footer, (1, 1, 1, 1, 1, 1, 1), gap=max(3, metrics.gap // 2))
        labels = (
            ("back", self.tr("back"), True),
            ("previous", "< " + self.tr("training_previous"), editor.page > 0),
            ("next", self.tr("training_next") + " >", editor.page + 1 < editor.page_count),
            ("reset", self.tr("training_defaults"), True),
            ("load", self.tr("training_load_named"), bool(editor.named_configs())),
            ("save", self.tr("training_save_named"), True),
            ("apply", self.tr("training_apply"), True),
        )
        buttons.extend(
            Button(key, label, rect, enabled=enabled)
            for (key, label, enabled), rect in zip(labels, columns)
        )
        for button in buttons:
            button.hovered = button.rect.contains(self.game.mouse_position)
        self.advanced_buttons = buttons
        return panel

    def _advanced_action(self, key):
        editor = self.advanced_editor
        if key == "back":
            self.view = "setup"
            self.advanced_editor = None
        elif key == "previous":
            editor.change_page(-1)
        elif key == "next":
            editor.change_page(1)
        elif key == "reset":
            editor.reset_profile()
            self.advanced_message = self.tr("advanced_restored", name=self.translate(editor.profile_label))
        elif key == "load":
            self.advanced_dialog = "load"
            self.advanced_named_page = 0
            self.advanced_named_selected = 0
        elif key == "save":
            self.advanced_dialog = "save"
            self.advanced_name_input.value = ""
            self.advanced_name_input.focused = True
        elif key == "apply":
            try:
                overrides = validate_overrides(editor.overrides())
                self.advanced_overrides[self.kind] = overrides
            except (OSError, RuntimeError, ValueError) as error:
                self.advanced_message = self.translate(str(error))
                return
            count = editor.changed_count
            self.message = (
                self.tr("advanced_applied", count=count)
                if count
                else self.tr("advanced_defaults")
            )
            self.message_color = self.game.palette.accent
            self.view = "setup"
            self.advanced_editor = None
        elif key.startswith("profile:"):
            editor.switch_profile(int(key.split(":", 1)[1]))

    def _advanced_dialog_rects(self):
        panel = self.game.layout.centered_panel(0.70, 0.72, max_width=760)
        gap = self.game.layout.gap
        button_height = max(40, min(50, self.game.layout.target_height))
        cancel = RectSpec(panel.x + gap, panel.bottom - gap - button_height, (panel.width - gap * 3) // 2, button_height)
        confirm = RectSpec(cancel.right + gap, cancel.y, cancel.width, button_height)
        return panel, cancel, confirm

    def _advanced_named_page_metrics(self, panel):
        row_height = max(32, min(42, self.game.layout.target_height))
        available = max(1, panel.height - 64 - row_height - self.game.layout.gap * 2)
        page_size = max(1, min(8, available // (row_height + 3)))
        return row_height, page_size

    def _check_advanced_dialog(self):
        editor = self.advanced_editor
        if self.advanced_dialog == "save":
            for event in self.game.events:
                if event.type != pg.KEYDOWN:
                    continue
                if event.key == pg.K_ESCAPE:
                    self.game.BACK_KEY = False
                    self.advanced_dialog = None
                    self.advanced_name_input.focused = False
                    return
                if event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                    try:
                        editor.save_named(self.advanced_name_input.value)
                    except (OSError, ValueError) as error:
                        self.advanced_name_input.error = self.translate(str(error))
                        return
                    self.advanced_message = self.tr("advanced_saved", name=self.advanced_name_input.value.strip())
                    self.advanced_dialog = None
                    self.advanced_name_input.focused = False
                    self.game.START_KEY = False
                    return
                if self.advanced_name_input.handle_event(event) and event.key == pg.K_BACKSPACE:
                    self.game.BACK_KEY = False
            if self.game.mouse_clicked:
                _panel, cancel, confirm = self._advanced_dialog_rects()
                if cancel.contains(self.game.mouse_position):
                    self.advanced_dialog = None
                    self.advanced_name_input.focused = False
                elif confirm.contains(self.game.mouse_position):
                    try:
                        editor.save_named(self.advanced_name_input.value)
                    except (OSError, ValueError) as error:
                        self.advanced_name_input.error = self.translate(str(error))
                        return
                    self.advanced_message = self.tr("advanced_saved", name=self.advanced_name_input.value.strip())
                    self.advanced_dialog = None
                    self.advanced_name_input.focused = False
            return

        names = editor.named_configs()
        dialog_panel, _cancel, _confirm = self._advanced_dialog_rects()
        _row_height, page_size = self._advanced_named_page_metrics(dialog_panel)
        page_count = max(1, math.ceil(len(names) / page_size))
        self.advanced_named_page = max(0, min(self.advanced_named_page, page_count - 1))
        visible = names[
            self.advanced_named_page * page_size :
            self.advanced_named_page * page_size + page_size
        ]
        if self.game.BACK_KEY:
            self.advanced_dialog = None
            self.game.BACK_KEY = False
            return
        if self.game.LEFT_KEY:
            self.advanced_named_page = max(0, self.advanced_named_page - 1)
            self.advanced_named_selected = 0
        elif self.game.RIGHT_KEY:
            self.advanced_named_page = min(page_count - 1, self.advanced_named_page + 1)
            self.advanced_named_selected = 0
        elif self.game.UP_KEY and visible:
            self.advanced_named_selected = (self.advanced_named_selected - 1) % len(visible)
        elif self.game.DOWN_KEY and visible:
            self.advanced_named_selected = (self.advanced_named_selected + 1) % len(visible)
        if self.game.START_KEY and visible:
            editor.load_named(visible[self.advanced_named_selected])
            self.advanced_message = self.tr("advanced_loaded", name=visible[self.advanced_named_selected])
            self.advanced_dialog = None
            self.game.START_KEY = False
            return
        if self.game.mouse_clicked:
            panel, cancel, _confirm = self._advanced_dialog_rects()
            row_height, _page_size = self._advanced_named_page_metrics(panel)
            for index, name in enumerate(visible):
                rect = RectSpec(panel.x + self.game.layout.gap, panel.y + 64 + index * (row_height + 3), panel.width - self.game.layout.gap * 2, row_height)
                if rect.contains(self.game.mouse_position):
                    editor.load_named(name)
                    self.advanced_message = self.tr("advanced_loaded", name=name)
                    self.advanced_dialog = None
                    return
            if cancel.contains(self.game.mouse_position):
                self.advanced_dialog = None

    def _check_advanced_input(self):
        editor = self.advanced_editor
        self._prepare_advanced_layout()
        if self.advanced_dialog:
            self._check_advanced_dialog()
            return
        if editor.editing_key:
            for event in self.game.events:
                if event.type != pg.KEYDOWN:
                    continue
                if event.key == pg.K_ESCAPE:
                    editor.finish_edit(cancel=True)
                    self.game.BACK_KEY = False
                    return
                if event.key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_TAB):
                    editor.finish_edit()
                    self.game.START_KEY = False
                    return
                value = editor.value(editor.editing_key)
                if event.key == pg.K_BACKSPACE:
                    editor.set_edit_value(value[:-1])
                    self.game.BACK_KEY = False
                    return
                if event.unicode and event.unicode.isprintable() and len(value) < 120:
                    editor.set_edit_value(value + event.unicode)
                    return
            if not self.game.mouse_clicked:
                return
            # A click on the field being edited keeps editing; a click anywhere else
            # commits it and then does what the click would normally do.
            if any(rect.contains(self.game.mouse_position) and field.key == editor.editing_key for field, rect in self.advanced_field_rects):
                return
            editor.finish_edit()
        if self.game.BACK_KEY:
            self._advanced_action("back")
            return
        if self.game.mouse_wheel:
            editor.change_page(-1 if self.game.mouse_wheel > 0 else 1)
        if self.game.UP_KEY and editor.page_fields:
            editor.selected = (editor.selected - 1) % len(editor.page_fields)
        elif self.game.DOWN_KEY and editor.page_fields:
            editor.selected = (editor.selected + 1) % len(editor.page_fields)
        elif self.game.LEFT_KEY:
            editor.change_page(-1)
        elif self.game.RIGHT_KEY:
            editor.change_page(1)
        if self.game.mouse_clicked:
            for button in self.advanced_buttons:
                if button.hit_test(self.game.mouse_position):
                    self._advanced_action(button.key)
                    return
            for index, (field, rect) in enumerate(self.advanced_field_rects):
                if rect.contains(self.game.mouse_position):
                    editor.selected = index
                    editor.begin_edit(field.key)
                    return
        if self.game.START_KEY and editor.page_fields:
            editor.begin_edit(editor.page_fields[editor.selected].key)

    def _draw_advanced_dialog(self):
        shade = pg.Surface((self.game.DISPLAY_W, self.game.DISPLAY_H), pg.SRCALPHA)
        shade.fill((0, 0, 0, 175))
        self.game.display.blit(shade, (0, 0))
        panel, cancel, confirm = self._advanced_dialog_rects()
        self._draw_cockpit_panel(panel, accent=self.game.palette.accent)
        if self.advanced_dialog == "save":
            self.game.draw_text(self.tr("advanced_save_title"), self.game.layout.font_large, panel.center[0], panel.y + 38)
            input_rect = pg.Rect(panel.x + self.game.layout.gap, panel.y + 88, panel.width - self.game.layout.gap * 2, max(44, self.game.layout.target_height))
            pg.draw.rect(self.game.display, self.game.palette.panel_alt, input_rect, border_radius=RADIUS_SM)
            pg.draw.rect(self.game.display, self.game.palette.accent, input_rect, BORDER, border_radius=RADIUS_SM)
            self.game.draw_text_left(self.advanced_name_input.value or self.tr("advanced_name_placeholder"), self.game.layout.font_normal, input_rect.x + 12, input_rect.centery, self.game.palette.text if self.advanced_name_input.value else self.game.palette.muted, input_rect.width - 24)
            if self.advanced_name_input.error:
                self.game.draw_text_left(self.advanced_name_input.error, self.game.layout.font_small, input_rect.x, input_rect.bottom + 20, self.game.palette.danger, input_rect.width)
            buttons = (
                Button("cancel", self.tr("cancel"), cancel),
                Button("save", self.tr("editor_save"), confirm),
            )
        else:
            names = self.advanced_editor.named_configs()
            row_height, page_size = self._advanced_named_page_metrics(panel)
            page_count = max(1, math.ceil(len(names) / page_size))
            visible = names[
                self.advanced_named_page * page_size :
                self.advanced_named_page * page_size + page_size
            ]
            self.game.draw_text(self.tr("advanced_load_title"), self.game.layout.font_large, panel.center[0], panel.y + 38)
            for index, name in enumerate(visible):
                rect = RectSpec(panel.x + self.game.layout.gap, panel.y + 64 + index * (row_height + 3), panel.width - self.game.layout.gap * 2, row_height)
                Button(f"named:{index}", name, rect, selected=index == self.advanced_named_selected).draw(self.game.display, pg.font.Font(self.game.font_name, self.game.layout.font_small), self.game.palette)
            buttons = (
                Button("cancel", self.tr("cancel"), cancel),
                Button("page", self.tr("advanced_page_hint", page=self.advanced_named_page + 1, pages=page_count), confirm, enabled=False),
            )
        for button in buttons:
            button.draw(self.game.display, pg.font.Font(self.game.font_name, self.game.layout.font_small), self.game.palette)

    def draw_advanced_neat(self):
        editor = self.advanced_editor
        self.draw_background()
        panel = self._prepare_advanced_layout()
        self.draw_title(
            self.tr("training_neat_config"),
            self.tr("training_page", current=editor.page + 1, total=editor.page_count),
        )
        self._draw_cockpit_panel(panel, accent=self.game.palette.accent)
        font = pg.font.Font(self.game.font_name, self.game.layout.font_caption)
        for button in self.advanced_buttons:
            button.draw(self.game.display, font, self.game.palette)
        for index, (field, rect) in enumerate(self.advanced_field_rects):
            selected = index == editor.selected
            editing = field.key == editor.editing_key
            box = pg.Rect(rect.x, rect.y, rect.width, rect.height)
            pg.draw.rect(self.game.display, self.game.palette.hover if selected else self.game.palette.panel_alt, box, border_radius=RADIUS_SM)
            pg.draw.rect(self.game.display, self.game.palette.accent if selected else self.game.palette.border, box, BORDER if selected else BORDER_HAIRLINE, border_radius=RADIUS_SM)
            label_width = max(170, rect.width * 54 // 100)
            self.game.draw_text_left(f"{field.section}  /  {field.option}", self.game.layout.font_caption, rect.x + 10, rect.y + rect.height // 2, self.game.palette.muted if field.locked else self.game.palette.text, label_width - 16)
            value = editor.value(field.key) + (" |" if editing else "")
            self.game.draw_text_left(value, self.game.layout.font_caption, rect.x + label_width, rect.y + rect.height // 2, self.game.palette.muted if field.locked else self.game.palette.accent, rect.width - label_width - 10)
            if field.locked:
                self.game.draw_text_left(self.tr("training_locked"), 8, rect.right - 58, rect.y + rect.height // 2, self.game.palette.muted, 52)
        note = self.advanced_message or self.tr("training_overrides_note", count=editor.changed_count)
        self.game.draw_text_left(note, self.game.layout.font_caption, panel.x + self.game.layout.gap, panel.bottom - max(50, self.game.layout.target_height) - 5, self.game.palette.accent, panel.width - self.game.layout.gap * 2)
        if self.advanced_dialog:
            self._draw_advanced_dialog()
