from __future__ import annotations

from typing import TYPE_CHECKING

import pygame as pg

from py_game.menu.base_menu import Menu
from py_game.settings import AppSettings
from py_game.language import LANGUAGE_CODES, get_language, next_language_code
from py_game.ui.form import FormRow, draw_form, hit_part, place_rows, slider_fraction
from py_game.ui.layout import RectSpec
from py_game.ui.widgets import Button

if TYPE_CHECKING:
    from py_game.game import Game


class OptionsMenu(Menu):
    RESOLUTIONS = (
        (640, 480),
        (800, 600),
        (1024, 768),
        (1280, 720),
        (1600, 900),
        (1920, 1080),
        (2560, 1440),
    )
    RESOLUTION_ROW = 2
    FORM_ROWS = 8  # language ... LAN port; Reset and Back follow as buttons
    # row index -> (settings field, minimum, maximum, step)
    SLIDERS = {3: ("master_volume", 0, 100, 5), 4: ("ai_delay_ms", 0, 5000, 50)}

    def __init__(self, game: "Game"):
        super().__init__(game)
        self.selected = 0
        self.placed = []
        self._dragging = None  # index of the slider being dragged
        self.message = self.tr("settings_auto_save")
        self.message_color = self.game.palette.muted

    def _form_rows(self):
        settings, text = self.game.settings, self.tr
        on_off = lambda value: text("on") if value else text("off")
        return [
            FormRow(
                "language", text("settings_language"), "choice",
                choices=tuple(get_language(code).name for code in LANGUAGE_CODES),
                active=LANGUAGE_CODES.index(settings.language),
            ),
            FormRow("fullscreen", text("settings_fullscreen"), "toggle",
                    value=on_off(settings.fullscreen), on=settings.fullscreen),
            FormRow("resolution", text("settings_resolution"), "dropdown",
                    value=f"{settings.width} × {settings.height}"),
            FormRow("volume", text("settings_volume"), "slider",
                    value=f"{settings.master_volume}%", fraction=settings.master_volume / 100),
            FormRow("ai_delay", text("settings_ai_delay"), "slider",
                    value=f"{settings.ai_delay_ms} ms", fraction=settings.ai_delay_ms / 5000),
            FormRow("tooltips", text("settings_tooltips"), "toggle",
                    value=on_off(settings.show_tooltips), on=settings.show_tooltips),
            FormRow("player_name", text("settings_player_name"), "field", value=settings.player_name),
            FormRow("lan_port", text("settings_lan_port"), "field", value=str(settings.lan_port)),
        ]

    @staticmethod
    def _step(value, direction, minimum, maximum, amount):
        return max(minimum, min(maximum, value + direction * amount))

    def _resolution_options(self):
        current = (self.game.settings.width, self.game.settings.height)
        # A maximized or hand-resized window rarely matches a preset, so its
        # real size is listed first to keep it visible and selectable.
        if current in self.RESOLUTIONS:
            return list(self.RESOLUTIONS)
        return [current, *self.RESOLUTIONS]

    def _resolution_buttons(self, options, highlighted):
        """Lay the dropdown out directly below the Resolution row."""
        anchor = self._build_rows()[self.RESOLUTION_ROW].control
        metrics = self.game.layout
        row_height = anchor.height
        top = min(
            anchor.bottom,
            self.game.DISPLAY_H - metrics.margin - row_height * len(options),
        )
        mouse = self.game.mouse_position
        buttons = []
        for index, (width, height) in enumerate(options):
            rect = RectSpec(anchor.x, top + index * row_height, anchor.width, row_height)
            buttons.append(
                Button(
                    key=str(index),
                    label=f"{width} × {height}",
                    rect=rect,
                    selected=index == highlighted,
                    hovered=rect.contains(mouse),
                )
            )
        return buttons

    def _draw_resolution_dropdown(self, buttons):
        self._draw_menu()
        shade = pg.Surface((self.game.DISPLAY_W, self.game.DISPLAY_H), pg.SRCALPHA)
        shade.fill((0, 0, 0, 120))
        self.game.display.blit(shade, (0, 0))
        self.draw_buttons(buttons)

    def _choose_resolution(self):
        """Show the resolution dropdown; return the chosen size or None if closed."""
        options = self._resolution_options()
        current = (self.game.settings.width, self.game.settings.height)
        highlighted = options.index(current)
        self.game.reset_keys()
        while self.game.running:
            self.begin_frame()
            buttons = self._resolution_buttons(options, highlighted)
            if self.game.BACK_KEY:
                return None
            if self.game.UP_KEY:
                highlighted = (highlighted - 1) % len(options)
            if self.game.DOWN_KEY:
                highlighted = (highlighted + 1) % len(options)
            if self.game.START_KEY:
                return options[highlighted]
            if self.game.mouse_clicked:
                clicked = self.clicked_button(buttons)
                return None if clicked is None else options[clicked]
            self._draw_resolution_dropdown(buttons)
            self.blit_screen()
        return None

    def _set_slider(self, row, fraction):
        field, low, high, step = self.SLIDERS[row]
        steps = round(fraction * (high - low) / step)
        setattr(self.game.settings, field, low + steps * step)

    def _edit(self, direction=1, activate=False, *, part=None, point=None):
        """Change the selected row: arrows pass a direction, Enter or a click ``activate``."""
        settings = self.game.settings
        if self.selected == 0:
            if part and part.startswith("choice:"):
                code = LANGUAGE_CODES[int(part.split(":")[1])]
            else:
                code = next_language_code(settings.language, direction)
            settings.language = code
            self.game.language = get_language(code)
        elif self.selected == 1:
            settings.fullscreen = not settings.fullscreen
        elif self.selected == self.RESOLUTION_ROW:
            if activate:
                size = self._choose_resolution()
                if size is None:
                    return
            else:
                try:
                    index = self.RESOLUTIONS.index((settings.width, settings.height))
                except ValueError:
                    index = self.RESOLUTIONS.index((AppSettings.width, AppSettings.height))
                size = self.RESOLUTIONS[(index + direction) % len(self.RESOLUTIONS)]
            settings.width, settings.height = size
        elif self.selected in self.SLIDERS:
            field, low, high, step = self.SLIDERS[self.selected]
            if point is not None:
                self._set_slider(self.selected, slider_fraction(self.placed[self.selected], point))
            elif activate:
                return  # Enter does nothing on a slider; arrows and the mouse change it
            else:
                setattr(settings, field, self._step(getattr(settings, field), direction, low, high, step))
        elif self.selected == 5:
            settings.show_tooltips = not settings.show_tooltips
        elif self.selected == 6:
            value = self._text_dialog(self.tr("settings_player_name"), settings.player_name, 24)
            if value and value.strip():
                settings.player_name = value.strip()
        elif self.selected == 7:
            value = self._text_dialog(self.tr("settings_lan_port"), str(settings.lan_port), 5, str.isdigit)
            if value:
                port = int(value)
                if not 1024 <= port <= 65535:
                    self.message = self.tr("lan_port_error")
                    self.message_color = self.game.palette.danger
                    return
                settings.lan_port = port
        elif self.selected == self.FORM_ROWS:  # Reset defaults
            if not self.confirm_action(
                self.tr("settings_reset_title"),
                (self.tr("settings_reset_detail"),),
                confirm_label=self.tr("settings_reset_action"),
                destructive=True,
            ):
                return
            self.game.settings = AppSettings()
        else:  # Back
            self.return_to_previous()
            return
        self._apply()

    def _apply(self):
        try:
            self.game.apply_settings()
            self.message = self.tr("settings_saved")
            self.message_color = self.game.palette.success
        except (OSError, ValueError) as error:
            self.message = str(error)
            self.message_color = self.game.palette.danger

    def _drag_slider(self):
        """Keep a slider following the mouse until the button is released."""
        if self._dragging is None:
            return
        self.selected = self._dragging
        self._set_slider(self._dragging, slider_fraction(self.placed[self._dragging], self.game.mouse_position))
        if self.game.mouse_released:
            self._dragging = None
            self._apply()

    def check_input(self):
        count = self.FORM_ROWS + 2
        if self.game.BACK_KEY:
            self.return_to_previous()
            return
        if self._dragging is not None:
            self._drag_slider()
            return
        if self.game.UP_KEY:
            self.selected = (self.selected - 1) % count
        if self.game.DOWN_KEY:
            self.selected = (self.selected + 1) % count
        if self.selected < self.FORM_ROWS:
            if self.game.LEFT_KEY:
                self._edit(-1)
            elif self.game.RIGHT_KEY:
                self._edit(1)
        if self.game.mouse_clicked:
            position = self.game.mouse_position
            for index, placed in enumerate(self.placed):
                if placed.rect.contains(position):
                    self.selected = index
                    part = hit_part(placed, position)
                    if part == "track":
                        self._dragging = index
                        self._drag_slider()
                    elif part is not None or placed.row.kind in ("dropdown", "field"):
                        self._edit(1, activate=True, part=part)
                    return
            clicked = self.clicked_button()
            if clicked is not None:
                self.selected = self.FORM_ROWS + clicked
                self._edit(1, activate=True)
        elif self.game.START_KEY:
            self._edit(1, activate=True)

    def _build_rows(self):
        metrics = self.game.layout
        width = min(int(self.game.DISPLAY_W * 0.70), round(860 * max(1.0, metrics.scale)))
        area = RectSpec(
            (self.game.DISPLAY_W - width) // 2,
            int(self.game.DISPLAY_H * 0.18),
            width,
            int(self.game.DISPLAY_H * 0.72),
        )
        rects = metrics.vertical_rows(self.FORM_ROWS + 1, area)
        self.placed = place_rows(self._form_rows(), rects[:-1], metrics)
        reset, back = metrics.columns(rects[-1], (1, 1))
        self.buttons = [
            Button("reset", self.tr("settings_reset"), reset, selected=self.selected == self.FORM_ROWS),
            Button("back", self.tr("back"), back, selected=self.selected == self.FORM_ROWS + 1),
        ]
        return self.placed

    def _draw_menu(self):
        self.draw_background()
        self.draw_title(
            self.tr("settings_title"),
            self.tr("settings_subtitle"),
        )
        draw_form(self.game, self.placed, self.selected)
        self.draw_buttons()
        self.draw_message(self.message, self.message_color)

    def display_menu(self):
        self.run_display = True
        while self.run_display and self.game.running:
            self.begin_frame()
            self._build_rows()
            self.check_input()
            if not self.run_display:
                break
            self._draw_menu()
            self.blit_screen()

    def _text_dialog(self, title, initial, max_length, validator=None):
        return self.prompt_text(
            title,
            initial,
            max_length=max_length,
            validator=validator,
        )
