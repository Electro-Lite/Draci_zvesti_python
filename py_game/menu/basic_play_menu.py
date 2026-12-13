from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

import pygame as pg

from py_game.match_setup import (
    ControllerKind,
    ControllerSpec,
    create_player,
    discover_player_artifacts,
    validate_match_setup,
)
from py_game.menu.base_menu import Menu
from py_game.ui.deck_preview import draw_deck_strip
from py_game.ui.form import FormRow, draw_form, hit_part, place_rows
from py_game.ui.layout import RectSpec
from py_game.ui.outlook import draw_corner_chances, line_height, outlook_chances
from py_game.ui.widgets import Button
from utils.database_utils import DBUtil

if TYPE_CHECKING:
    from py_game.game import Game
from py_game.theme import BORDER, BORDER_HAIRLINE, BORDER_SELECTED, RADIUS_LG, RADIUS_SM


class PlayMenuState(Enum):
    P1_CONTROLLER = 0
    P1_DECK = 1
    P1_MODEL = 2
    P2_CONTROLLER = 3
    P2_DECK = 4
    P2_MODEL = 5
    START = 6
    BACK = 7


class BasicPlayMenu(Menu):
    def __init__(self, game: "Game"):
        super().__init__(game)
        self.previous_menu = None
        self.state_index = 0
        self.states = list(PlayMenuState)
        self.controller_kinds = list(ControllerKind)
        self.p1_controller_index = 0
        self.p2_controller_index = 1
        self.p1_deck_id = None
        self.p2_deck_id = None
        self.p1_model_index = 0
        self.p2_model_index = 0
        self.artifacts = {1: [], 2: []}
        self.deck_options = DBUtil().get_all_deck_options()
        self.deck_ids = [deck_id for deck_id, _name in self.deck_options]
        self.decks = {1: None, 2: None}
        self.panels = {}
        self.outlook = []
        self.message = ""
        self.message_color = self.game.WHITE

    @property
    def state(self):
        return self.states[self.state_index]

    def _controller(self, player_number: int) -> ControllerKind:
        index = (
            self.p1_controller_index
            if player_number == 1
            else self.p2_controller_index
        )
        return self.controller_kinds[index]

    def _controller_label(self, player_number: int) -> str:
        return self.tr(f"controller_{self._controller(player_number).name.lower()}")

    def _deck_label(self, deck_id: str | None) -> str:
        if not deck_id:
            return self.tr("select_deck")
        return next(
            (name for current_id, name in self.deck_options if current_id == deck_id),
            deck_id,
        )

    def _model_path(self, player_number: int) -> str | None:
        artifacts = self.artifacts[player_number]
        if not artifacts:
            return None
        index = self.p1_model_index if player_number == 1 else self.p2_model_index
        return str(artifacts[index % len(artifacts)].path)

    def _model_artifact(self, player_number: int):
        artifacts = self.artifacts[player_number]
        if not artifacts:
            return None
        index = self.p1_model_index if player_number == 1 else self.p2_model_index
        return artifacts[index % len(artifacts)]

    def _refresh_player_artifacts(self, player_number: int):
        deck_id = self.p1_deck_id if player_number == 1 else self.p2_deck_id
        deck = DBUtil().load_deck(deck_id) if deck_id else None
        self.decks[player_number] = deck
        self.outlook = outlook_chances(self.decks[1], self.decks[2])
        self.artifacts[player_number] = (
            discover_player_artifacts(deck) if deck is not None else []
        )
        if player_number == 1:
            self.p1_model_index = 0
        else:
            self.p2_model_index = 0

    def _controller_spec(self, player_number: int) -> ControllerSpec:
        kind = self._controller(player_number)
        artifact = (
            self._model_artifact(player_number)
            if kind == ControllerKind.TRAINED_AI
            else None
        )
        return ControllerSpec(
            kind,
            str(artifact.path) if artifact else None,
            artifact.manifest.deck_signature if artifact else None,
        )

    def _cycle(self, attribute: str, count: int, direction: int):
        if count:
            setattr(self, attribute, (getattr(self, attribute) + direction) % count)

    def _handle_horizontal(self, direction: int):
        if self.state == PlayMenuState.P1_CONTROLLER:
            self._cycle("p1_controller_index", len(self.controller_kinds), direction)
        elif self.state == PlayMenuState.P2_CONTROLLER:
            self._cycle("p2_controller_index", len(self.controller_kinds), direction)
        elif self.state == PlayMenuState.P1_MODEL:
            self._cycle("p1_model_index", len(self.artifacts[1]), direction)
        elif self.state == PlayMenuState.P2_MODEL:
            self._cycle("p2_model_index", len(self.artifacts[2]), direction)

    def _choose_deck(self, player_number: int):
        choice = self.select_deck_dialog(
            self.tr("choose_player_deck", number=player_number),
            self.deck_options,
        )
        if choice is not None:
            if player_number == 1:
                self.p1_deck_id = choice
            else:
                self.p2_deck_id = choice
            self._refresh_player_artifacts(player_number)

    def _start_match(self):
        db = DBUtil()
        deck_1 = db.load_deck(self.p1_deck_id) if self.p1_deck_id else None
        deck_2 = db.load_deck(self.p2_deck_id) if self.p2_deck_id else None
        spec_1 = self._controller_spec(1)
        spec_2 = self._controller_spec(2)
        try:
            validate_match_setup(deck_1, deck_2, spec_1, spec_2)
            if spec_1.kind == ControllerKind.TRAINED_AI:
                create_player(1, deck_1, spec_1)
            if spec_2.kind == ControllerKind.TRAINED_AI:
                create_player(2, deck_2, spec_2)
        except ValueError as error:
            self.message = str(error)
            self.message_color = self.game.palette.danger
            return

        self.game.p1_deck_id = self.p1_deck_id
        self.game.p2_deck_id = self.p2_deck_id
        self.game.p1_controller = spec_1
        self.game.p2_controller = spec_2
        self.run_display = False
        self.game.curr_menu = None
        self.game.playing = True
        self.game.game_loop()
        if self.game.running:
            self.game.curr_menu = self
            self.run_display = True

    def _return(self):
        self.return_to_previous()

    def _activate_current(self):
        if self.state == PlayMenuState.P1_DECK:
            self._choose_deck(1)
        elif self.state == PlayMenuState.P2_DECK:
            self._choose_deck(2)
        elif self.state in (
            PlayMenuState.P1_CONTROLLER,
            PlayMenuState.P2_CONTROLLER,
            PlayMenuState.P1_MODEL,
            PlayMenuState.P2_MODEL,
        ):
            self._handle_horizontal(1)
        elif self.state == PlayMenuState.START:
            self._start_match()
        elif self.state == PlayMenuState.BACK:
            self._return()

    PLAYER_STATES = {
        1: {"controller": PlayMenuState.P1_CONTROLLER, "deck": PlayMenuState.P1_DECK, "model": PlayMenuState.P1_MODEL},
        2: {"controller": PlayMenuState.P2_CONTROLLER, "deck": PlayMenuState.P2_DECK, "model": PlayMenuState.P2_MODEL},
    }

    def _state_enabled(self, state: PlayMenuState) -> bool:
        if state == PlayMenuState.P1_MODEL:
            return self._controller(1) == ControllerKind.TRAINED_AI
        if state == PlayMenuState.P2_MODEL:
            return self._controller(2) == ControllerKind.TRAINED_AI
        return True

    def _move(self, direction: int):
        """Up/Down step through the states, skipping a model row that does not apply."""
        for _ in self.states:
            self.state_index = (self.state_index + direction) % len(self.states)
            if self._state_enabled(self.state):
                return

    def _click_player(self, number: int, position) -> bool:
        panel = self.panels[number]
        states = self.PLAYER_STATES[number]
        for placed in panel["rows"]:
            if not placed.rect.contains(position) or not placed.row.enabled:
                continue
            self.state_index = self.states.index(states[placed.row.key])
            part = hit_part(placed, position)
            if placed.row.key == "controller" and part:
                setattr(self, f"p{number}_controller_index", int(part.split(":")[1]))
            elif placed.row.key == "deck":
                self._choose_deck(number)
            elif placed.row.key == "model" and part:
                self._handle_horizontal(-1 if part == "prev" else 1)
            return True
        if panel["strip"].contains(position):
            self.state_index = self.states.index(states["deck"])
            self._choose_deck(number)
            return True
        return False

    def check_input(self):
        if self.game.LEFT_KEY:
            self._handle_horizontal(-1)
        if self.game.RIGHT_KEY:
            self._handle_horizontal(1)
        if self.game.UP_KEY:
            self._move(-1)
        if self.game.DOWN_KEY:
            self._move(1)
        if self.game.BACK_KEY:
            self._return()
            return
        if self.game.mouse_clicked:
            position = self.game.mouse_position
            if self._click_player(1, position) or self._click_player(2, position):
                return
            clicked = self.clicked_button()
            if clicked is not None:
                self.state_index = self.states.index((PlayMenuState.START, PlayMenuState.BACK)[clicked])
                self._activate_current()
        elif self.game.START_KEY:
            self._activate_current()

    def _model_label(self, player_number: int) -> str:
        if self._controller(player_number) != ControllerKind.TRAINED_AI:
            return self.tr("model_not_used")
        deck_id = self.p1_deck_id if player_number == 1 else self.p2_deck_id
        if not deck_id:
            return self.tr("select_deck_first")
        artifact = self._model_artifact(player_number)
        if artifact is None:
            return self.tr("no_trained_model")
        return artifact.label

    def _player_rows(self, number: int) -> list[FormRow]:
        trained = self._controller(number) == ControllerKind.TRAINED_AI
        deck_id = self.p1_deck_id if number == 1 else self.p2_deck_id
        controller_index = self.p1_controller_index if number == 1 else self.p2_controller_index
        return [
            FormRow(
                "controller", self.tr("local_controller"), "choice",
                choices=tuple(self.tr(f"controller_{kind.name.lower()}") for kind in self.controller_kinds),
                active=controller_index,
            ),
            FormRow("deck", self.tr("local_deck"), "dropdown", value=self._deck_label(deck_id)),
            FormRow(
                "model", self.tr("local_model"), "stepper", value=self._model_label(number),
                enabled=trained and bool(self.artifacts[number]),
            ),
        ]

    def _build_layout(self):
        """Two player panels side by side, with Start and Back centred below."""
        metrics, width, height = self.game.layout, self.game.DISPLAY_W, self.game.DISPLAY_H
        area = RectSpec(metrics.margin, int(height * 0.19), width - metrics.margin * 2, int(height * 0.60))
        footer_width = min(int(width * 0.5), round(560 * max(1.0, metrics.scale)))
        footer = RectSpec((width - footer_width) // 2, area.bottom + metrics.gap * 2, footer_width, metrics.target_height)
        row_height = min(metrics.target_height, max(28, area.height // 9))
        self.panels = {}
        for number, panel in zip((1, 2), metrics.columns(area, (1, 1), gap=metrics.gap * 2)):
            inner = panel.inset(metrics.gap)
            heading = round(metrics.font_large * 1.2)
            top = inner.y + heading + metrics.gap
            rects = [RectSpec(inner.x, top + i * (row_height + metrics.gap // 2), inner.width, row_height) for i in range(3)]
            strip_top = rects[-1].bottom + metrics.gap
            self.panels[number] = {
                "rect": panel,
                "heading": (inner.x + metrics.gap // 2, inner.y + heading // 2),
                # top right corner, beside the heading: both win chances of this player
                "chance_corner": (inner.right - metrics.gap // 2, inner.y + max(0, (heading - line_height(metrics) * 2) // 2)),
                "rows": place_rows(self._player_rows(number), rects, metrics, control_ratio=0.62),
                "strip": RectSpec(inner.x, strip_top, inner.width, max(1, inner.bottom - strip_top)),
            }
        start, back = metrics.columns(footer, (1, 1))
        self.buttons = [
            Button("start", self.tr("start_match"), start, selected=self.state == PlayMenuState.START),
            Button("back", self.tr("back"), back, selected=self.state == PlayMenuState.BACK),
        ]

    def _draw_menu(self):
        self.draw_background()
        self.draw_title(self.tr("local_title"), self.tr("local_subtitle"))
        palette, metrics = self.game.palette, self.game.layout
        for number, panel in self.panels.items():
            rect = panel["rect"]
            box = pg.Rect(rect.x, rect.y, rect.width, rect.height)
            pg.draw.rect(self.game.display, palette.panel, box, border_radius=RADIUS_LG)
            pg.draw.rect(self.game.display, palette.border, box, BORDER_HAIRLINE, border_radius=RADIUS_LG)
            x, y = panel["heading"]
            self.game.draw_text_left(
                self.tr("local_player", number=number), metrics.font_large, x, y, palette.text,
                box.width - metrics.gap * 2, heading=True,
            )
            states = self.PLAYER_STATES[number]
            selected = next((i for i, placed in enumerate(panel["rows"]) if states[placed.row.key] == self.state), -1)
            draw_form(self.game, panel["rows"], selected)
            corner = panel["chance_corner"]
            draw_corner_chances(
                self.game, [(key, chance if number == 1 else 1 - chance) for key, chance in self.outlook], *corner
            )
            deck = self.decks[number]
            draw_deck_strip(self.game, panel["strip"], deck, self.tr("select_deck"))
        self.draw_buttons()
        self.draw_message(self.message, self.message_color)

    def display_menu(self):
        self.run_display = True
        self.game.reset_keys()
        while self.run_display and self.game.running:
            self.begin_frame()
            self._build_layout()
            self.check_input()
            if not self.run_display:
                break
            self._draw_menu()
            self.blit_screen()

    def select_deck_dialog(
        self,
        title: str,
        deck_options: list[tuple[str, str]],
    ) -> str | None:
        if not deck_options:
            self.message = self.tr("create_deck_first")
            self.message_color = self.game.palette.danger
            return None

        selected = 0
        offset = 0
        page_size = 8
        while True:
            self.begin_frame()
            for event in self.game.events:
                if event.type == pg.QUIT:
                    self.game.running = False
                    return None
                if event.type == pg.KEYDOWN:
                    if event.key in (pg.K_ESCAPE, pg.K_BACKSPACE):
                        return None
                    if event.key in (pg.K_RETURN, pg.K_SPACE):
                        return deck_options[selected][0]
                    if event.key == pg.K_UP:
                        selected = (selected - 1) % len(deck_options)
                    if event.key == pg.K_DOWN:
                        selected = (selected + 1) % len(deck_options)
                elif event.type == pg.MOUSEWHEEL:
                    selected = (selected - event.y) % len(deck_options)

            if selected < offset:
                offset = selected
            elif selected >= offset + page_size:
                offset = selected - page_size + 1

            panel_spec = self.game.layout.centered_panel(0.64, 0.78)
            panel = pg.Rect(panel_spec.x, panel_spec.y, panel_spec.width, panel_spec.height)
            self.draw_background()
            pg.draw.rect(self.game.display, self.game.palette.panel, panel)
            pg.draw.rect(self.game.display, self.game.palette.border, panel, BORDER)
            self.game.draw_text(
                title,
                self.TEXT_LARGE,
                self.mid_w,
                panel.y + self.game.layout.margin,
                heading=True,
            )
            visible = deck_options[offset : offset + page_size]
            list_top = panel.y + self.game.layout.font_large + self.game.layout.margin * 2
            row_height = max(34, (panel.bottom - list_top - self.game.layout.margin) // page_size)
            row_rects = []
            for row, (_deck_id, deck_name) in enumerate(visible):
                absolute_index = offset + row
                rect = pg.Rect(panel.x + self.game.layout.margin, list_top + row * row_height, panel.width - self.game.layout.margin * 2, row_height - 4)
                row_rects.append((absolute_index, rect))
                hovered = rect.collidepoint(self.game.mouse_position)
                pg.draw.rect(
                    self.game.display,
                    self.game.palette.hover if hovered else self.game.palette.panel_alt,
                    rect,
                    border_radius=RADIUS_SM,
                )
                if absolute_index == selected:
                    pg.draw.rect(self.game.display, self.game.palette.selected, rect, BORDER_SELECTED, border_radius=RADIUS_SM)
                self.game.draw_text_left(
                    deck_name,
                    self.TEXT_NORMAL,
                    rect.x + self.game.layout.gap,
                    rect.centery,
                    self.game.ORANGE if absolute_index == selected else self.game.WHITE,
                    rect.width - self.game.layout.gap * 2,
                )
            if self.game.mouse_clicked:
                for absolute_index, rect in row_rects:
                    if rect.collidepoint(self.game.mouse_position):
                        return deck_options[absolute_index][0]
            self.game.window.blit(self.game.display, (0, 0))
            pg.display.update()
            self.game.reset_keys()
            self.game.clock.tick(60)
