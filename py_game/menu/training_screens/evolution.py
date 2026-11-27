"""The deck-evolution results screens and deck adoption."""

from __future__ import annotations

from pathlib import Path

import pygame as pg

from neat_ai.player_artifacts import (
    discover_player_artifacts as discover_manifest_artifacts,
)
from py_game.deck_editor import DeckBuilderMenu
from py_game.deck_adoption import (
    AdoptableDeck,
    DeckAdoptionConflict,
    DeckAdoptionError,
    DeckAdoptionService,
)
from py_game.evolution_presentation import EvolutionPresentation
from py_game.runtime_paths import data_path
from utils.database_utils import DBUtil
from py_game.ui.layout import RectSpec
from py_game.ui.evolution_dashboard import evolution_dashboard_layout
from py_game.ui.widgets import Button, TextInput
from py_game.runtime_paths import PROJECT_ROOT
from py_game.training_lifecycle import ArenaDestination
from py_game.theme import BORDER, BORDER_HAIRLINE, RADIUS_SM


class EvolutionScreen:
    """Methods for the deck-evolution results screens and deck adoption."""

    def _evolution_selected(self, detail: EvolutionPresentation | None):
        if detail is None or not detail.decks:
            self.evolution_selected_deck_id = None
            return None
        selected = detail.deck(self.evolution_selected_deck_id)
        if selected is None:
            self.evolution_selected_deck_id = detail.default_deck_id
            selected = detail.deck(self.evolution_selected_deck_id)
        if selected is None:
            selected = detail.decks[0]
            self.evolution_selected_deck_id = selected.deck_id
        return selected

    def _cycle_evolution_filter(self, detail, direction=1):
        generations = sorted(
            {deck.generation for deck in detail.decks if deck.generation},
            reverse=True,
        )
        options = [None, *generations]
        try:
            index = options.index(self.evolution_generation_filter)
        except ValueError:
            index = 0
        self.evolution_generation_filter = options[(index + direction) % len(options)]
        self.evolution_deck_scroll = 0

    def _check_evolution_dashboard_input(self):
        if self.game.BACK_KEY:
            self._leave_evolution_results()
            return
        pages = self._dashboard_pages()
        detail = (
            self.dashboard_insights.evolution
            if self.dashboard_insights is not None
            else None
        )
        step = max(48, self.game.layout.target_height)
        action_indices = [
            index
            for index, button in enumerate(self.dashboard_buttons)
            if not button.key.startswith("page:")
        ]
        for event in self.game.events:
            if event.type != pg.KEYDOWN:
                continue
            if event.key == pg.K_PAGEUP:
                self.dashboard_scroll -= self.game.DISPLAY_H // 2
            elif event.key == pg.K_PAGEDOWN:
                self.dashboard_scroll += self.game.DISPLAY_H // 2
            elif event.key == pg.K_HOME:
                self.dashboard_scroll = 0
            elif event.key == pg.K_END:
                self.dashboard_scroll = self.dashboard_max_scroll
            elif event.key == pg.K_f and detail is not None:
                self._cycle_evolution_filter(detail)
            elif (
                event.key == pg.K_a
                and self.dashboard_page == 1
                and detail is not None
            ):
                self._activate_evolution_button("adopt", detail)
            elif event.key == pg.K_TAB:
                self.evolution_focus = (
                    "actions" if self.evolution_focus != "actions" else "decks"
                )
                if self.evolution_focus == "actions" and action_indices:
                    self.dashboard_action = action_indices[0]
        if self.game.LEFT_KEY:
            if self.evolution_focus == "actions" and action_indices:
                try:
                    index = action_indices.index(self.dashboard_action)
                except ValueError:
                    index = 0
                self.dashboard_action = action_indices[(index - 1) % len(action_indices)]
            else:
                self.dashboard_page = (self.dashboard_page - 1) % len(pages)
                self.dashboard_scroll = 0
        elif self.game.RIGHT_KEY:
            if self.evolution_focus == "actions" and action_indices:
                try:
                    index = action_indices.index(self.dashboard_action)
                except ValueError:
                    index = -1
                self.dashboard_action = action_indices[(index + 1) % len(action_indices)]
            else:
                self.dashboard_page = (self.dashboard_page + 1) % len(pages)
                self.dashboard_scroll = 0
        if self.game.mouse_wheel:
            if (
                self.evolution_deck_viewport is not None
                and self.evolution_deck_viewport.contains(self.game.mouse_position)
                and self.evolution_deck_keys
            ):
                self.evolution_deck_scroll = max(
                    0,
                    min(
                        max(0, len(self.evolution_deck_keys) - 7),
                        self.evolution_deck_scroll - self.game.mouse_wheel,
                    ),
                )
            else:
                self.dashboard_scroll -= self.game.mouse_wheel * step
        self.dashboard_scroll = max(
            0, min(self.dashboard_scroll, self.dashboard_max_scroll)
        )
        if (
            self.evolution_focus != "actions"
            and self.dashboard_page in {1, 2, 3}
            and self.evolution_deck_keys
        ):
            try:
                index = self.evolution_deck_keys.index(
                    self.evolution_selected_deck_id
                )
            except ValueError:
                index = 0
            if self.game.UP_KEY:
                index = max(0, index - 1)
            elif self.game.DOWN_KEY:
                index = min(len(self.evolution_deck_keys) - 1, index + 1)
            self.evolution_selected_deck_id = self.evolution_deck_keys[index]
            if index < self.evolution_deck_scroll:
                self.evolution_deck_scroll = index
            elif index >= self.evolution_deck_scroll + 7:
                self.evolution_deck_scroll = index - 6
        if self.game.mouse_clicked:
            for key, rect in self.evolution_deck_rects:
                if rect.contains(self.game.mouse_position):
                    self.evolution_focus = "decks"
                    self.evolution_selected_deck_id = key
                    if self._is_double_click(key):
                        self._activate_evolution_button("adopt", detail)
                    return
            for index, button in enumerate(self.dashboard_buttons):
                if not button.hit_test(self.game.mouse_position) or not button.enabled:
                    continue
                self.dashboard_action = index
                self.evolution_focus = (
                    "actions" if not button.key.startswith("page:") else "decks"
                )
                self._activate_evolution_button(button.key, detail)
                return
        if (
            self.game.START_KEY
            and self.evolution_focus == "actions"
            and self.dashboard_buttons
        ):
            button = self.dashboard_buttons[
                self.dashboard_action % len(self.dashboard_buttons)
            ]
            if button.enabled:
                self._activate_evolution_button(button.key, detail)

    def _activate_evolution_button(self, key, detail):
        if key == "back":
            self._leave_evolution_results()
        elif key == "previous":
            self.dashboard_page = (self.dashboard_page - 1) % 5
            self.dashboard_scroll = 0
        elif key == "next":
            self.dashboard_page = (self.dashboard_page + 1) % 5
            self.dashboard_scroll = 0
        elif key.startswith("page:"):
            self.dashboard_page = int(key.split(":", 1)[1])
            self.dashboard_scroll = 0
        elif key == "filter" and detail is not None:
            self._cycle_evolution_filter(detail)
        elif key == "adopt" and detail is not None:
            selected = self._evolution_selected(detail)
            if selected is not None:
                artifact_path = getattr(selected, "player_artifact_path", None)
                manifest_path = (
                    str(Path(artifact_path).with_suffix(".player.json"))
                    if artifact_path
                    else None
                )
                if manifest_path is None:
                    project_root = PROJECT_ROOT
                    artifacts = discover_manifest_artifacts(
                        (
                            data_path("trained_ai"),
                            data_path(".ui_training"),
                            project_root / "neat_ai" / "trained_ai",
                        ),
                        selected.card_ids,
                    )
                    if artifacts:
                        manifest_path = str(artifacts[0].manifest_path)
                self._begin_adoption(
                    AdoptableDeck(
                        selected.deck_id,
                        selected.name,
                        selected.card_ids,
                        f"Evolution run DB {detail.training_id} · {selected.name}",
                        manifest_path,
                    )
                )

    def _leave_evolution_results(self):
        if str(getattr(self.dashboard_item, "status", "")).lower() == "paused":
            self.dashboard_results_opened = False
            self.dashboard_page = 0
            self.dashboard_scroll = 0
            self.dashboard_action = 0
            self.evolution_focus = "actions"
            return
        self.view = "runs"
        self.dashboard_item = None

    def _begin_adoption(self, source: AdoptableDeck):
        if (
            self._arena_destination() != ArenaDestination.RESULTS
            or str(getattr(self.dashboard_item, "status", "")).lower()
            != "completed"
        ):
            self.message = "Decks can be adopted only from completed results"
            self.message_color = self.game.palette.danger
            return
        self.adoption_source = source
        suggested = f"{source.source_name} copy"[:32]
        self.adoption_input = TextInput(suggested, max_length=32, focused=True)
        self.adoption_error = ""
        self.adoption_conflict_id = None
        self.adoption_receipt = None
        self.adoption_action = 1

    def _close_adoption(self):
        self.adoption_source = None
        self.adoption_error = ""
        self.adoption_conflict_id = None
        self.adoption_receipt = None
        self.adoption_buttons = []
        self.adoption_action = 1

    def _save_adoption(self):
        if self.adoption_source is None:
            return
        try:
            database = DBUtil()
            receipt = DeckAdoptionService(database).adopt(
                self.adoption_source,
                self.adoption_input.value,
            )
        except DeckAdoptionConflict as error:
            self.adoption_error = str(error)
            self.adoption_conflict_id = error.existing_deck_id
            self.adoption_action = 0
            return
        except DeckAdoptionError as error:
            self.adoption_error = str(error)
            self.adoption_conflict_id = None
            return
        self.adoption_receipt = receipt
        self.adoption_source = None
        self.adoption_error = ""
        self.adoption_conflict_id = None
        self.adoption_action = 0
        # Refresh user-facing sources only after persistence and verification.
        self.deck_options = database.get_all_deck_options()
        self.deck_ids = [deck_id for deck_id, _name in self.deck_options]
        self.cockpit.deck_ids = tuple(self.deck_ids)

    def _open_adopted_deck(self, deck_id):
        if not deck_id:
            return
        self._close_adoption()
        self.run_display = False
        editor = DeckBuilderMenu(self.game, deck_id)
        self.game.curr_menu = editor
        editor.previous_menu = self
        editor.display_menu()

    def _check_adoption_input(self):
        if self.game.BACK_KEY:
            self._close_adoption()
            return
        if self.adoption_receipt is not None:
            if self.game.LEFT_KEY or self.game.RIGHT_KEY:
                self.adoption_action = 1 - self.adoption_action
        else:
            for event in self.game.events:
                if event.type == pg.KEYDOWN and event.key in (
                    pg.K_RETURN,
                    pg.K_KP_ENTER,
                    pg.K_ESCAPE,
                ):
                    continue
                self.adoption_input.handle_event(event)
            if self.game.LEFT_KEY:
                self.adoption_action = max(0, self.adoption_action - 1)
            elif self.game.RIGHT_KEY:
                self.adoption_action = min(
                    (2 if self.adoption_conflict_id else 1),
                    self.adoption_action + 1,
                )
        selected = None
        if self.game.mouse_clicked:
            selected = next(
                (
                    button
                    for button in self.adoption_buttons
                    if button.hit_test(self.game.mouse_position)
                ),
                None,
            )
        elif self.game.START_KEY:
            if self.adoption_buttons:
                selected = self.adoption_buttons[
                    self.adoption_action % len(self.adoption_buttons)
                ]
            elif self.adoption_receipt is None:
                self._save_adoption()
                return
        if selected is None:
            return
        if selected.key in {"cancel", "back_results"}:
            self._close_adoption()
        elif selected.key == "save":
            self._save_adoption()
        elif selected.key == "open_existing":
            self._open_adopted_deck(self.adoption_conflict_id)
        elif selected.key == "open_editor":
            self._open_adopted_deck(self.adoption_receipt.deck_id)

    def _draw_adoption_overlay(self):
        if self.adoption_source is None and self.adoption_receipt is None:
            return
        metrics = self.game.layout
        shade = pg.Surface((self.game.DISPLAY_W, self.game.DISPLAY_H), pg.SRCALPHA)
        shade.fill((0, 0, 0, 205))
        self.game.display.blit(shade, (0, 0))
        panel_spec = metrics.centered_panel(0.76, 0.76)
        panel = self._draw_dashboard_panel(panel_spec, accent=self.game.palette.accent)
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        y = panel.y + metrics.margin
        self.adoption_buttons = []
        if self.adoption_receipt is not None:
            receipt = self.adoption_receipt
            self.game.draw_text_left("DECK ADDED TO MY DECKS", metrics.font_large, x, y, self.game.palette.text, width, heading=True)
            y += metrics.font_large + metrics.gap
            self.game.draw_text_left(receipt.name, metrics.font_normal, x, y, self.game.palette.success, width)
            y += metrics.font_normal * 2
            lines = (
                f"Fresh user deck ID: {receipt.deck_id}",
                f"Exact composition preserved: {len(receipt.card_ids)} cards",
                f"Original source remains unchanged: {receipt.source_id}",
                "Classification verified: My deck · not AI-generated",
                (
                    "Trained AI adopted for this exact composition"
                    if receipt.player_artifact_path
                    else "No compatible trained AI was available for this source"
                ),
            )
            for line in lines:
                self.game.draw_text_left(line, metrics.font_small, x, y, self.game.palette.text, width)
                y += metrics.font_normal * 2
            labels = (("back_results", "Back to results"), ("open_editor", "Open in deck editor"))
        else:
            source = self.adoption_source
            self.game.draw_text_left("SAVE A COPY TO MY DECKS", metrics.font_large, x, y, self.game.palette.text, width, heading=True)
            y += metrics.font_large + metrics.gap
            self.game.draw_text_left("The generated training source stays unchanged.", metrics.font_small, x, y, self.game.palette.muted, width)
            y += metrics.font_normal * 2
            field = pg.Rect(x, y, width, metrics.target_height)
            pg.draw.rect(self.game.display, self.game.palette.panel_alt, field, border_radius=RADIUS_SM)
            pg.draw.rect(self.game.display, self.game.palette.accent, field, BORDER, border_radius=RADIUS_SM)
            self.game.draw_text_left(self.adoption_input.value or "New deck name", metrics.font_normal, field.x + metrics.gap, field.centery, self.game.palette.text if self.adoption_input.value else self.game.palette.muted, field.width - metrics.gap * 2)
            y = field.bottom + metrics.gap * 2
            self.game.draw_text_left(f"Source: {source.source_label}", metrics.font_small, x, y, self.game.palette.text, width)
            y += metrics.font_normal
            self.game.draw_text_left(f"Composition: {len(source.card_ids)} cards · exact IDs and copy counts", metrics.font_small, x, y, self.game.palette.text, width)
            y += metrics.font_normal + metrics.gap
            counts = {}
            for card_id in source.card_ids:
                counts[card_id] = counts.get(card_id, 0) + 1
            composition = " · ".join(f"{card_id} ×{count}" for card_id, count in counts.items())
            self._draw_wrapped_text(composition, max(9, metrics.font_small - 2), x, y, width, max_lines=4, color=self.game.palette.muted)
            y += metrics.font_small * 4 + metrics.gap
            if self.adoption_error:
                self._draw_wrapped_text(self.adoption_error, metrics.font_small, x, y, width, max_lines=2, color=self.game.palette.danger)
            labels = [
                ("cancel", "Cancel"),
                (
                    "save",
                    "Save deck + trained AI"
                    if source.player_artifact_manifest
                    else "Save as my deck",
                ),
            ]
            if self.adoption_conflict_id:
                labels.append(("open_existing", "Open existing deck"))
        gap = metrics.gap
        button_width = (width - gap * (len(labels) - 1)) // len(labels)
        button_y = panel.bottom - metrics.margin - metrics.target_height
        for index, (key, label) in enumerate(labels):
            rect = RectSpec(x + index * (button_width + gap), button_y, button_width, metrics.target_height)
            self.adoption_buttons.append(Button(key, label, rect, selected=index == self.adoption_action, hovered=rect.contains(self.game.mouse_position)))
        self.draw_buttons(self.adoption_buttons)

    def _draw_evolution_navigation(self, layout, detail):
        pages = self._dashboard_pages()
        self.dashboard_buttons = []
        if layout.mode == "wide":
            panel = self._draw_dashboard_panel(layout.navigation, accent=self.game.palette.border)
            self.game.draw_text_left(
                self.tr("evolution_navigation"),
                self.game.layout.font_small,
                panel.x + self.game.layout.gap,
                panel.y + self.game.layout.margin,
                self.game.palette.accent,
                panel.width - self.game.layout.gap * 2,
            )
            y = panel.y + self.game.layout.margin + self.game.layout.font_normal * 2
            for index, label in enumerate(pages):
                rect = RectSpec(
                    panel.x + self.game.layout.gap,
                    y,
                    panel.width - self.game.layout.gap * 2,
                    self.game.layout.target_height,
                )
                self.dashboard_buttons.append(
                    Button(
                        f"page:{index}",
                        f"0{index + 1}  {label}",
                        rect,
                        selected=index == self.dashboard_page,
                        hovered=rect.contains(self.game.mouse_position),
                    )
                )
                y += self.game.layout.target_height + self.game.layout.gap
            y = max(y + self.game.layout.gap, panel.bottom - self.game.layout.target_height * 4)
            self.game.draw_text_left(
                f"RUN DB {detail.training_id}",
                max(9, self.game.layout.font_small - 2),
                panel.x + self.game.layout.gap,
                y,
                (105, 172, 225),
                panel.width - self.game.layout.gap * 2,
            )
            self.game.draw_text_left(
                detail.run_label,
                max(9, self.game.layout.font_small - 2),
                panel.x + self.game.layout.gap,
                y + self.game.layout.font_normal,
                self.game.palette.text,
                panel.width - self.game.layout.gap * 2,
            )
        else:
            panel = self._draw_dashboard_panel(layout.navigation, accent=self.game.palette.border)
            gap = max(3, self.game.layout.gap // 2)
            width = (panel.width - gap * 6) // 5
            compact_labels = ("Pulse", "Decks", "Match", "Cards", "Study")
            for index, label in enumerate(compact_labels):
                rect = RectSpec(
                    panel.x + gap + index * (width + gap),
                    panel.y + self.game.layout.gap,
                    width,
                    panel.height - self.game.layout.gap * 2,
                )
                self.dashboard_buttons.append(
                    Button(
                        f"page:{index}",
                        f"{index + 1} {label}",
                        rect,
                        selected=index == self.dashboard_page,
                        hovered=rect.contains(self.game.mouse_position),
                    )
                )
        self.draw_buttons(self.dashboard_buttons)

    def _draw_evolution_footer(self, footer, detail, selected):
        back_label = (
            self.tr("training_back_runs")
            if str(getattr(self.dashboard_item, "status", "")).lower() == "paused"
            else self.tr("training_back_runs")
        )
        labels = [
            ("back", back_label),
            ("previous", self.tr("training_previous")),
            ("next", self.tr("training_next")),
        ]
        if self.dashboard_page == 1:
            filter_name = (
                "All generations"
                if self.evolution_generation_filter is None
                else f"Generation {self.evolution_generation_filter}"
            )
            labels.append(
                (
                    "filter",
                    "Filter"
                    if self.game.DISPLAY_W < 900
                    else f"Filter: {filter_name}",
                )
            )
            if self._dashboard_results_are_completed():
                labels.append(
                    (
                        "adopt",
                        "Adopt"
                        if self.game.DISPLAY_W < 900
                        else "Adopt selected deck",
                    )
                )
        gap = self.game.layout.gap
        width = (footer.width - gap * (len(labels) - 1)) // len(labels)
        footer_buttons = []
        first_footer_index = len(self.dashboard_buttons)
        for index, (key, label) in enumerate(labels):
            rect = RectSpec(
                footer.x + index * (width + gap), footer.y, width, footer.height
            )
            footer_buttons.append(
                Button(
                    key,
                    label,
                    rect,
                    enabled=key != "adopt" or bool(selected and selected.card_ids),
                    selected=(
                        self.evolution_focus == "actions"
                        and first_footer_index + index == self.dashboard_action
                    ),
                    hovered=rect.contains(self.game.mouse_position),
                )
            )
        self.dashboard_buttons.extend(footer_buttons)
        self.draw_buttons(footer_buttons)

    def _draw_evolution_run_pulse(self, content, detail):
        metrics = self.game.layout
        x, width = content.x, content.width
        y = content.y
        first, final = detail.first_generation, detail.final_generation
        hero_height = max(
            165,
            metrics.margin * 3
            + metrics.font_normal
            + metrics.font_large
            + metrics.font_small,
        )
        hero = self._draw_dashboard_panel(
            RectSpec(x, y, width, hero_height), accent=self.game.palette.success
        )
        self.game.draw_text_left(self.tr("evolution_completed_evidence"), metrics.font_normal, hero.x + metrics.margin, hero.y + metrics.margin, self.game.palette.text, hero.width - metrics.margin * 2)
        generation_text = (
            self.tr("evolution_outer_generations", done=final.generation, total=detail.requested_outer_generations or final.generation)
            if final else "No generation rows"
        )
        self.game.draw_text_left(generation_text, metrics.font_large, hero.x + metrics.margin, hero.y + metrics.margin + metrics.font_normal * 2, self.game.palette.success, hero.width - metrics.margin * 2)
        self.game.draw_text_left(
            self.tr("evolution_pairings", count=f"{detail.coverage.scored_pairings:,}"),
            metrics.font_small,
            hero.x + metrics.margin,
            hero.bottom - metrics.margin,
            self.game.palette.muted,
            hero.width - metrics.margin * 2,
        )
        y = hero.bottom + metrics.gap
        detail_height = max(
            300,
            metrics.margin * 2 + metrics.font_normal * 2 + metrics.font_normal * 10,
        )
        left, right = metrics.columns(RectSpec(x, y, width, detail_height), (0.53, 0.47))
        generation_panel = self._draw_dashboard_panel(left, accent=(105, 172, 225))
        self.game.draw_text_left(self.tr("evolution_generation_work"), metrics.font_normal, generation_panel.x + metrics.margin, generation_panel.y + metrics.margin, self.game.palette.text, generation_panel.width - metrics.margin * 2)
        chart = pg.Rect(generation_panel.x + metrics.margin, generation_panel.y + metrics.margin + metrics.font_normal * 2, generation_panel.width - metrics.margin * 2, generation_panel.height - metrics.margin * 3 - metrics.font_normal * 2)
        max_count = max((row.contenders for row in detail.generations), default=1)
        if detail.generations:
            slot = max(3, chart.width // len(detail.generations))
            for index, row in enumerate(detail.generations):
                height = round(chart.height * row.contenders / max_count)
                bar = pg.Rect(chart.x + index * slot + 2, chart.bottom - height, max(2, slot - 4), height)
                pg.draw.rect(self.game.display, (105, 172, 225), bar, border_radius=3)
        evidence = self._draw_dashboard_panel(right, accent=self.game.palette.accent)
        self.game.draw_text_left(self.tr("evolution_evidence_readiness"), metrics.font_normal, evidence.x + metrics.margin, evidence.y + metrics.margin, self.game.palette.text, evidence.width - metrics.margin * 2)
        facts = (
            (self.tr("evolution_genome_rows"), self.tr("evolution_recorded", count=f"{detail.coverage.genome_rows:,}")),
            (self.tr("evolution_matchup_rows"), self.tr("evolution_scored", count=f"{detail.coverage.scored_pairings:,}")),
            (self.tr("evolution_compositions"), self.tr("evolution_stored_lists", count=f"{detail.coverage.stored_compositions:,}")),
            (self.tr("evolution_fixed_benchmark"), self.tr("evolution_not_recorded")),
            (self.tr("evolution_live_detail"), self.tr("evolution_not_streamed")),
        )
        fy = evidence.y + metrics.margin + metrics.font_normal * 2
        for label, value in facts:
            half = evidence.width // 2 - metrics.margin
            label_size = self._fitted_text_size(label, max(9, metrics.font_small - 2), half, minimum=7)
            value_size = self._fitted_text_size(value, max(9, metrics.font_small - 2), half, minimum=7)
            self.game.draw_text_left(label, label_size, evidence.x + metrics.margin, fy, self.game.palette.muted, half)
            self.game.draw_text_left(value, value_size, evidence.x + evidence.width // 2, fy, self.game.palette.text, half)
            fy += metrics.font_normal * 2
        y += detail_height + metrics.gap
        guard = self._draw_dashboard_panel(RectSpec(x, y, width, 155), accent=self.game.palette.danger)
        self.game.draw_text_left(self.tr("evolution_read_correctly"), metrics.font_normal, guard.x + metrics.margin, guard.y + metrics.margin, self.game.palette.text, guard.width - metrics.margin * 2)
        self._draw_wrapped_text(
            self.tr("evolution_interpretation"),
            metrics.font_small,
            guard.x + metrics.margin,
            guard.y + metrics.margin + metrics.font_normal * 2,
            guard.width - metrics.margin * 2,
            max_lines=4,
            color=self.game.palette.muted,
        )
        if detail.issues:
            y = guard.bottom + metrics.gap
            issue_height = max(
                100,
                metrics.font_normal * 2
                + min(3, len(detail.issues)) * metrics.font_normal * 2,
            )
            issue_panel = self._draw_dashboard_panel(
                RectSpec(x, y, width, issue_height),
                accent=self.game.palette.danger,
            )
            self.game.draw_text_left(
                "HISTORICAL DATA LIMITATIONS",
                metrics.font_small,
                issue_panel.x + metrics.margin,
                issue_panel.y + metrics.margin,
                self.game.palette.danger,
                issue_panel.width - metrics.margin * 2,
                heading=True,
            )
            issue_y = issue_panel.y + metrics.margin + metrics.font_normal * 2
            for issue in detail.issues[:3]:
                self._draw_wrapped_text(
                    f"• {issue}",
                    max(9, metrics.font_small - 2),
                    issue_panel.x + metrics.margin,
                    issue_y,
                    issue_panel.width - metrics.margin * 2,
                    max_lines=2,
                    color=self.game.palette.text,
                )
                issue_y += metrics.font_normal * 2

    def _draw_evolution_fitness_chart(self, panel, detail):
        metrics = self.game.layout
        self.game.draw_text_left("RELATIVE FITNESS ENVELOPE", metrics.font_normal, panel.x + metrics.margin, panel.y + metrics.margin, self.game.palette.text, panel.width - metrics.margin * 2, heading=True)
        self.game.draw_text_left("Generation-local score range · not absolute deck quality", max(9, metrics.font_small - 2), panel.x + metrics.margin, panel.y + metrics.margin + metrics.font_normal, self.game.palette.muted, panel.width - metrics.margin * 2)
        chart = pg.Rect(panel.x + metrics.margin, panel.y + metrics.margin + metrics.font_normal * 3, panel.width - metrics.margin * 2, panel.height - metrics.margin * 2 - metrics.font_normal * 3)
        rows = detail.generations
        if len(rows) < 2:
            self.game.draw_text("Insufficient generation history", metrics.font_small, chart.centerx, chart.centery, self.game.palette.muted)
            return
        low = min(row.worst for row in rows)
        high = max(row.best for row in rows)
        span = max(1.0, high - low)
        def points(attribute):
            return [
                (
                    chart.x + round(index * chart.width / (len(rows) - 1)),
                    chart.bottom - round((getattr(row, attribute) - low) / span * chart.height),
                )
                for index, row in enumerate(rows)
            ]
        pg.draw.lines(self.game.display, self.game.palette.success, False, points("best"), 3)
        pg.draw.lines(self.game.display, self.game.palette.danger, False, points("worst"), 3)
        zero_y = chart.bottom - round((0 - low) / span * chart.height)
        if chart.y <= zero_y <= chart.bottom:
            pg.draw.line(self.game.display, self.game.palette.accent, (chart.x, zero_y), (chart.right, zero_y), 1)

    def _draw_evolution_deck_browser(self, panel, detail, selected):
        metrics = self.game.layout
        decks = sorted(
            (
                deck for deck in detail.decks
                if self.evolution_generation_filter is None
                or deck.generation == self.evolution_generation_filter
            ),
            key=lambda deck: (
                deck.generation,
                deck.relative_fitness if deck.relative_fitness is not None else float("-inf"),
                deck.deck_id,
            ),
            reverse=True,
        )
        self.evolution_deck_keys = tuple(deck.deck_id for deck in decks)
        if selected is not None and selected.deck_id not in self.evolution_deck_keys and decks:
            selected = decks[0]
            self.evolution_selected_deck_id = selected.deck_id
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        y = panel.y + metrics.margin
        self.game.draw_text_left("GENERATED DECKS", metrics.font_normal, x, y, self.game.palette.text, width, heading=True)
        y += metrics.font_normal
        filter_name = "all generations" if self.evolution_generation_filter is None else f"generation {self.evolution_generation_filter}"
        self.game.draw_text_left(f"{len(decks)} stored · {filter_name} · F changes filter", max(9, metrics.font_small - 2), x, y, self.game.palette.muted, width)
        y += metrics.font_normal + metrics.gap
        view = RectSpec(x, y, width, max(1, panel.bottom - metrics.margin - y))
        self.evolution_deck_viewport = view
        capacity = max(1, min(7, view.height // max(44, metrics.target_height)))
        max_start = max(0, len(decks) - capacity)
        self.evolution_deck_scroll = min(self.evolution_deck_scroll, max_start)
        visible = decks[self.evolution_deck_scroll:self.evolution_deck_scroll + capacity]
        self.evolution_deck_rects = []
        row_height = max(42, metrics.target_height)
        old_clip = self.game.display.get_clip()
        self.game.display.set_clip(pg.Rect(view.x, view.y, view.width, view.height).clip(old_clip))
        for index, deck in enumerate(visible):
            rect = RectSpec(view.x, view.y + index * row_height, view.width - 6, row_height - 4)
            self.evolution_deck_rects.append((deck.deck_id, rect))
            chosen = selected is not None and deck.deck_id == selected.deck_id
            pg.draw.rect(self.game.display, self.game.palette.panel_alt, pg.Rect(rect.x, rect.y, rect.width, rect.height), border_radius=RADIUS_SM)
            pg.draw.rect(self.game.display, self.game.palette.selected if chosen else self.game.palette.border, pg.Rect(rect.x, rect.y, rect.width, rect.height), BORDER if chosen else BORDER_HAIRLINE, border_radius=RADIUS_SM)
            self.game.draw_text_left(deck.name, max(10, metrics.font_small - 2), rect.x + metrics.gap, rect.center[1], self.game.palette.text, rect.width * 65 // 100)
            score = "unscored" if deck.relative_fitness is None else f"{deck.relative_fitness:+.1f} relative"
            self.game.draw_text_left(score, max(9, metrics.font_small - 3), rect.x + rect.width * 66 // 100, rect.center[1], self.game.palette.success if (deck.relative_fitness or 0) >= 0 else self.game.palette.danger, rect.width * 32 // 100)
        self.game.display.set_clip(old_clip)

    def _draw_evolution_composition_panel(self, panel, selected):
        metrics = self.game.layout
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        y = panel.y + metrics.margin
        self.game.draw_text_left("SELECTED DECK COMPOSITION", metrics.font_normal, x, y, self.game.palette.text, width, heading=True)
        y += metrics.font_normal
        if selected is None:
            self.game.draw_text_left("No generated deck selected", metrics.font_small, x, y + metrics.gap, self.game.palette.muted, width)
            return
        self.game.draw_text_left(f"{selected.name} · generation {selected.generation} · exact stored card IDs", max(9, metrics.font_small - 2), x, y, self.game.palette.muted, width)
        y += metrics.font_normal + metrics.gap
        if not selected.cards:
            self._draw_wrapped_text(
                "No recoverable card composition was stored for this historical deck. Adoption is disabled.",
                metrics.font_small,
                x,
                y,
                width,
                max_lines=3,
                color=self.game.palette.danger,
            )
            return
        for card in selected.cards:
            row = pg.Rect(x, y, width, max(24, metrics.font_small + 7))
            pg.draw.rect(self.game.display, self.game.palette.panel_alt, row, border_radius=RADIUS_SM)
            color = self._counter_card_color(card.color, self.game.palette)
            pg.draw.rect(self.game.display, color, (row.x, row.y, 5, row.height), border_radius=RADIUS_SM)
            self.game.draw_text_left(card.name, metrics.font_small, row.x + metrics.gap, row.centery, self.game.palette.text, row.width - 80)
            self.game.draw_text_left(f"×{card.copies}", metrics.font_small, row.right - 55, row.centery, color, 50)
            y += row.height + 4

    def _draw_evolution_population(self, content, detail, selected):
        metrics = self.game.layout
        chart_height = 260
        chart_panel = self._draw_dashboard_panel(RectSpec(content.x, content.y, content.width, chart_height), accent=(105, 172, 225))
        self._draw_evolution_fitness_chart(chart_panel, detail)
        y = content.y + chart_height + metrics.gap
        remaining = content.bottom - y
        if content.width >= 850:
            left, right = metrics.columns(RectSpec(content.x, y, content.width, remaining), (0.43, 0.57))
        else:
            half = max(420, (remaining - metrics.gap) // 2)
            left = RectSpec(content.x, y, content.width, half)
            right = RectSpec(content.x, left.bottom + metrics.gap, content.width, half)
        browser = self._draw_dashboard_panel(left, accent=self.game.palette.accent)
        composition = self._draw_dashboard_panel(right, accent=self.game.palette.success)
        self._draw_evolution_deck_browser(browser, detail, selected)
        self._draw_evolution_composition_panel(composition, selected)

    def _draw_evolution_matchups(self, content, detail, selected):
        metrics = self.game.layout
        panel = self._draw_dashboard_panel(content, accent=self.game.palette.accent)
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        y = panel.y + metrics.margin
        self.game.draw_text_left("LOCAL MATCHUPS", metrics.font_normal, x, y, self.game.palette.text, width, heading=True)
        y += metrics.font_normal
        self.game.draw_text_left(
            f"Selected: {selected.name if selected else 'none'} · scores are deck-relative fitness, never win rates",
            metrics.font_small, x, y, self.game.palette.muted, width,
        )
        y += metrics.font_normal + metrics.gap
        rows = detail.deck_matchups(selected.deck_id if selected else None)
        if not rows:
            self.game.draw_text_left("No scheduled pairing rows for this deck", metrics.font_small, x, y, self.game.palette.muted, width)
        for row in rows:
            rect = pg.Rect(x, y, width, max(38, metrics.target_height - 4))
            pg.draw.rect(self.game.display, self.game.palette.panel_alt, rect, border_radius=RADIUS_SM)
            self.game.draw_text_left(row.opponent_name, metrics.font_small, rect.x + metrics.gap, rect.centery, self.game.palette.text, rect.width * 65 // 100)
            color = self.game.palette.success if row.relative_score >= 0 else self.game.palette.danger
            self.game.draw_text_left(f"{row.relative_score:+.1f} relative fitness", metrics.font_small, rect.x + rect.width * 66 // 100, rect.centery, color, rect.width * 32 // 100)
            y += rect.height + 5
        y += metrics.gap
        self._draw_wrapped_text(
            "Observed match_dbt scores have no W/D/L denominator. Run a separate 1,000-game Duel evaluation for a stable head-to-head comparison.",
            metrics.font_small, x, y, width, max_lines=4, color=self.game.palette.accent,
        )

    def _draw_evolution_composition(self, content, detail, selected):
        metrics = self.game.layout
        top_height = max(440, len(detail.card_signals) * 46 + 80)
        signals_panel = self._draw_dashboard_panel(RectSpec(content.x, content.y, content.width, top_height), accent=(105, 172, 225))
        x = signals_panel.x + metrics.margin
        width = signals_panel.width - metrics.margin * 2
        y = signals_panel.y + metrics.margin
        self.game.draw_text_left("CARD ADOPTION · FIRST VS FINAL GENERATION", metrics.font_normal, x, y, self.game.palette.text, width)
        y += metrics.font_normal + metrics.gap
        if not detail.card_signals:
            self._draw_wrapped_text(
                "No recoverable deck compositions are available for first-versus-final card analysis.",
                metrics.font_small,
                x,
                y,
                width,
                max_lines=3,
                color=self.game.palette.danger,
            )
            return
        for signal in detail.card_signals:
            first = signal.first_presence / max(1, signal.first_total)
            final = signal.final_presence / max(1, signal.final_total)
            self.game.draw_text_left(signal.name, max(9, metrics.font_small - 2), x, y, self.game.palette.text, width * 28 // 100)
            self.game.draw_text_left(f"{signal.first_presence}/{signal.first_total} → {signal.final_presence}/{signal.final_total} decks", max(9, metrics.font_small - 3), x + width * 30 // 100, y, self.game.palette.muted, width * 38 // 100)
            self.game.draw_text_left(f"mean copies when present {signal.first_mean_copies_when_present:.2f} → {signal.final_mean_copies_when_present:.2f}", max(9, metrics.font_small - 4), x + width * 68 // 100, y, self.game.palette.accent, width * 32 // 100)
            y += metrics.font_normal + 6
            bar = pg.Rect(x + width * 30 // 100, y - 8, width * 35 // 100, 6)
            self._draw_dashboard_bar(bar, final, self.game.palette.success if final >= first else self.game.palette.danger)
        note_y = signals_panel.bottom - metrics.margin * 2
        self.game.draw_text_left("Stored deck lists show composition presence—not draw, play, or ability-use frequency.", max(9, metrics.font_small - 2), x, note_y, self.game.palette.muted, width)

    def _draw_evolution_research(self, content, detail):
        metrics = self.game.layout
        intro = self._draw_dashboard_panel(RectSpec(content.x, content.y, content.width, 150), accent=self.game.palette.accent)
        self.game.draw_text_left("THE HONEST SPLIT", metrics.font_normal, intro.x + metrics.margin, intro.y + metrics.margin, self.game.palette.text, intro.width - metrics.margin * 2, heading=True)
        self._draw_wrapped_text("The Arena keeps bounded, run-scoped evidence live. Controller-level, multi-seed, uncertainty, and causal analyses belong in cached notebooks or raw SQL.", metrics.font_small, intro.x + metrics.margin, intro.y + metrics.margin + metrics.font_normal * 2, intro.width - metrics.margin * 2, max_lines=4, color=self.game.palette.muted)
        y = intro.bottom + metrics.gap
        columns = metrics.columns(RectSpec(content.x, y, content.width, 360), (0.34, 0.33, 0.33)) if content.width >= 850 else (
            RectSpec(content.x, y, content.width, 240),
            RectSpec(content.x, y + 250, content.width, 240),
            RectSpec(content.x, y + 500, content.width, 240),
        )
        groups = (
            ("ARENA · AVAILABLE NOW", self.game.palette.success, ("Run completion and integrity", "Population score spread", "Stored composition shifts", "Relative local matchup scores", "Source and denominators")),
            ("NOTEBOOK / PRECOMPUTE", self.game.palette.accent, ("Controller learning curves", "Held-out W/D/L aggregation", "Composition-aware archetypes", "Multi-seed replication tests", "Uncertainty and sensitivity")),
            ("NOT LOGGED FOR THIS RUN", self.game.palette.danger, ("Drawn-card win rate", "Played-card win rate", "Ability-use causal effects", "Turn-level timing effects", "Dragon-specific outcome paths")),
        )
        for spec, (title, color, rows) in zip(columns, groups):
            panel = self._draw_dashboard_panel(spec, accent=color)
            x = panel.x + metrics.margin
            yy = panel.y + metrics.margin
            self.game.draw_text_left(title, metrics.font_small, x, yy, color, panel.width - metrics.margin * 2, heading=True)
            yy += metrics.font_normal * 2
            for row in rows:
                self.game.draw_text_left(f"■  {row}", max(9, metrics.font_small - 2), x, yy, self.game.palette.text, panel.width - metrics.margin * 2)
                yy += metrics.font_normal * 2

    def _draw_evolution_dashboard(self, telemetry, detail):
        self.draw_background()
        if detail is None:
            self._draw_mission_placeholder(telemetry, self._dashboard_kind())
            return
        pages = self._dashboard_pages()
        self.dashboard_page %= len(pages)
        title = pages[self.dashboard_page].lower()
        completed = self._dashboard_results_are_completed()
        self.draw_title(
            f"{self.tr('evolution_title')} / {self.tr('evolution_run_pulse') if self.dashboard_page == 0 else title}",
            (
                self.tr("evolution_completed_run", id=detail.training_id)
                if completed
                else self.tr("evolution_partial_run", id=detail.training_id, status=self._status_display_label(telemetry.status).upper())
            )
            + " · " + self.tr("evolution_relative_note"),
        )
        compact = self.game.DISPLAY_W < 1050
        pulse_height = 850 + (150 if detail.issues else 0)
        heights = (pulse_height, 1180 if compact else 900, max(720, 150 + len(detail.deck_matchups(self.evolution_selected_deck_id)) * 45), max(760, len(detail.card_signals) * 46 + 110), 820 if compact else 560)
        layout = evolution_dashboard_layout(
            self.game.layout,
            content_height=heights[self.dashboard_page],
            scroll=self.dashboard_scroll,
        )
        self.dashboard_max_scroll = layout.max_scroll
        self.dashboard_scroll = min(self.dashboard_scroll, layout.max_scroll)
        selected = self._evolution_selected(detail)
        self._draw_evolution_navigation(layout, detail)
        self.game.display.set_clip(pg.Rect(layout.viewport.x, layout.viewport.y, layout.viewport.width, layout.viewport.height))
        self.evolution_deck_rects = []
        self.evolution_deck_viewport = None
        if self.dashboard_page == 0:
            self._draw_evolution_run_pulse(layout.content, detail)
        elif self.dashboard_page == 1:
            self._draw_evolution_population(layout.content, detail, selected)
        elif self.dashboard_page == 2:
            self._draw_evolution_matchups(layout.content, detail, selected)
        elif self.dashboard_page == 3:
            self._draw_evolution_composition(layout.content, detail, selected)
        else:
            self._draw_evolution_research(layout.content, detail)
        self.game.display.set_clip(None)
        self._draw_dashboard_scrollbar(layout.viewport)
        self._draw_evolution_footer(layout.footer, detail, selected)
