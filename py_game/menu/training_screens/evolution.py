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
from py_game.ui.stack import Stack
from py_game.ui.evolution_dashboard import evolution_dashboard_layout
from py_game.ui.widgets import Button, TextInput
from py_game.runtime_paths import PROJECT_ROOT
from py_game.training_lifecycle import ArenaDestination
from py_game.theme import BORDER, BORDER_HAIRLINE, BORDER_SELECTED, RADIUS_SM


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
        elif key == "help":
            self._show_help()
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
                        self.tr("evolution_run_source", id=detail.training_id, name=selected.name),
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
            self.message = self.tr("evolution_adopt_only_completed")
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
        palette = self.game.palette
        stack = self._panel_stack(panel)
        x, width = stack.x, stack.width
        self.adoption_buttons = []
        if self.adoption_receipt is not None:
            receipt = self.adoption_receipt
            stack.line(self.tr("adopt_receipt_title"), metrics.font_large, palette.text, heading=True)
            stack.line(receipt.name, metrics.font_normal, palette.success)
            stack.space()
            lines = (
                self.tr("adopt_receipt_id", id=receipt.deck_id),
                self.tr("adopt_receipt_composition", count=len(receipt.card_ids)),
                self.tr("adopt_receipt_source", source=receipt.source_id),
                self.tr("adopt_receipt_classification"),
                (
                    self.tr("adopt_receipt_ai")
                    if receipt.player_artifact_path
                    else self.tr("adopt_receipt_no_ai")
                ),
            )
            for line in lines:
                stack.line(line, metrics.font_small, palette.text)
                stack.space(metrics.gap // 2)
            labels = (("back_results", self.tr("adopt_back_results")), ("open_editor", self.tr("adopt_open_editor")))
        else:
            source = self.adoption_source
            stack.line(self.tr("adopt_save_title"), metrics.font_large, palette.text, heading=True)
            stack.line(self.tr("adopt_source_unchanged"), metrics.font_small, palette.muted)
            stack.space()
            field = pg.Rect(x, stack.y, width, metrics.target_height)
            pg.draw.rect(self.game.display, palette.panel_alt, field, border_radius=RADIUS_SM)
            pg.draw.rect(self.game.display, palette.accent, field, BORDER, border_radius=RADIUS_SM)
            self.game.draw_text_left(self.adoption_input.value or self.tr("adopt_new_name"), metrics.font_normal, field.x + metrics.gap, field.centery, palette.text if self.adoption_input.value else palette.muted, field.width - metrics.gap * 2)
            stack.block(field.height)
            stack.space()
            stack.line(self.tr("adopt_source", source=source.source_label), metrics.font_small, palette.text)
            stack.line(self.tr("adopt_composition", count=len(source.card_ids)), metrics.font_small, palette.text)
            stack.space()
            counts = {}
            for card_id in source.card_ids:
                counts[card_id] = counts.get(card_id, 0) + 1
            composition = " · ".join(f"{card_id} ×{count}" for card_id, count in counts.items())
            stack.wrapped(composition, metrics.font_caption, palette.muted, max_lines=4)
            if self.adoption_error:
                stack.space()
                stack.wrapped(self.translate(self.adoption_error), metrics.font_small, palette.danger, max_lines=2)
            labels = [
                ("cancel", self.tr("cancel")),
                (
                    "save",
                    self.tr("adopt_save_with_ai")
                    if source.player_artifact_manifest
                    else self.tr("adopt_save"),
                ),
            ]
            if self.adoption_conflict_id:
                labels.append(("open_existing", self.tr("adopt_open_existing")))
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
            metrics = self.game.layout
            stack = Stack(self.game, panel.x + metrics.gap, panel.y + metrics.margin, panel.width - metrics.gap * 2)
            stack.line(self.tr("evolution_navigation"), metrics.font_small, self.game.palette.accent)
            stack.space()
            for index, label in enumerate(pages):
                rect = RectSpec(stack.x, stack.y, stack.width, metrics.target_height)
                self.dashboard_buttons.append(
                    Button(
                        f"page:{index}",
                        f"0{index + 1}  {label}",
                        rect,
                        selected=index == self.dashboard_page,
                        hovered=rect.contains(self.game.mouse_position),
                    )
                )
                stack.block(metrics.target_height)
                stack.space()
            # The run identity sits at the foot of the panel, or just below the buttons if there is no room.
            identity_height = self.game.text_height(metrics.font_caption) * 2
            identity = Stack(self.game, stack.x, max(stack.y, panel.bottom - metrics.margin - identity_height), stack.width)
            identity.line(self.tr("evolution_run_db", id=detail.training_id), metrics.font_caption, self.game.palette.info)
            identity.line(detail.run_label, metrics.font_caption, self.game.palette.text)
        else:
            panel = self._draw_dashboard_panel(layout.navigation, accent=self.game.palette.border)
            gap = max(3, self.game.layout.gap // 2)
            width = (panel.width - gap * 6) // 5
            for index, label in enumerate(self._dashboard_pages()):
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
            ("help", self.tr("help_button")),
        ]
        if self.dashboard_page == 1:
            filter_name = (
                self.tr("evolution_all_generations")
                if self.evolution_generation_filter is None
                else self.tr("evolution_generation_n", number=self.evolution_generation_filter)
            )
            labels.append(
                (
                    "filter",
                    self.tr("training_filter")
                    if self.game.DISPLAY_W < 900
                    else self.tr("evolution_filter_value", name=filter_name),
                )
            )
            if self._dashboard_results_are_completed():
                labels.append(
                    (
                        "adopt",
                        self.tr("training_adopt")
                        if self.game.DISPLAY_W < 900
                        else self.tr("training_adopt_selected"),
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

    def _pulse_hero_content(self, stack, detail):
        metrics = self.game.layout
        final = detail.final_generation
        stack.line(self.tr("evolution_completed_evidence"), metrics.font_normal, self.game.palette.text)
        stack.line(
            self.tr("evolution_outer_generations", done=final.generation, total=detail.requested_outer_generations or final.generation)
            if final else self.tr("evolution_no_generation_rows"),
            metrics.font_large,
            self.game.palette.success,
        )
        stack.line(self.tr("evolution_pairings", count=f"{detail.coverage.scored_pairings:,}"), metrics.font_small, self.game.palette.muted)

    def _pulse_generations_content(self, stack, detail):
        metrics = self.game.layout
        palette = self.game.palette
        size = max(9, metrics.font_small - 1)
        stack.line(self.tr("evolution_generation_work"), metrics.font_normal, palette.text)
        stack.space()
        stack.cells(
            [
                (self.tr(key), palette.muted)
                for key in ("evolution_col_generation", "evolution_col_decks", "evolution_col_distinct", "evolution_col_pairings")
            ],
            size,
        )
        for row in detail.generations:
            stack.cells(
                [(f"{value:,}", palette.text) for value in (row.generation, row.contenders, row.exact_signatures, row.scored_pairings)],
                size,
            )
            stack.space(metrics.gap // 3)

    def _pulse_evidence_content(self, stack, detail):
        metrics = self.game.layout
        palette = self.game.palette
        stack.line(self.tr("evolution_evidence_readiness"), metrics.font_normal, palette.text)
        stack.space()
        facts = (
            (self.tr("evolution_genome_rows"), self.tr("evolution_recorded", count=f"{detail.coverage.genome_rows:,}")),
            (self.tr("evolution_matchup_rows"), self.tr("evolution_scored", count=f"{detail.coverage.scored_pairings:,}")),
            (self.tr("evolution_compositions"), self.tr("evolution_stored_lists", count=f"{detail.coverage.stored_compositions:,}")),
            (self.tr("evolution_fixed_benchmark"), self.tr("evolution_not_recorded")),
            (self.tr("evolution_live_detail"), self.tr("evolution_not_streamed")),
        )
        for label, value in facts:
            stack.row(
                label, value, metrics.font_caption, metrics.font_caption,
                palette.muted, palette.text, split=0.5, min_height=metrics.font_normal + metrics.gap,
            )

    def _pulse_issues_content(self, stack, detail):
        metrics = self.game.layout
        stack.line(self.tr("evolution_limitations"), metrics.font_small, self.game.palette.danger, heading=True)
        stack.space()
        for issue in detail.issues[:3]:
            stack.wrapped(f"• {self.translate(issue)}", metrics.font_caption, self.game.palette.text, max_lines=2)
            stack.space(metrics.gap // 2)

    def _overview_heights(self, detail, width):
        """Heights of the overview's hero, generation/evidence row and limitations panels at ``width``."""
        columns = self.game.layout.columns(RectSpec(0, 0, width, 1), (0.53, 0.47))
        hero = self._measured_height(self._pulse_hero_content, width, detail)
        row = max(
            self._measured_height(self._pulse_generations_content, columns[0].width, detail),
            self._measured_height(self._pulse_evidence_content, columns[1].width, detail),
        )
        issues = self._measured_height(self._pulse_issues_content, width, detail) if detail.issues else 0
        return hero, row, issues

    def _draw_evolution_run_pulse(self, content, detail):
        metrics = self.game.layout
        palette = self.game.palette
        hero_height, row_height, issue_height = self._overview_heights(detail, content.width)
        hero = self._draw_dashboard_panel(RectSpec(content.x, content.y, content.width, hero_height), accent=palette.success)
        self._pulse_hero_content(self._panel_stack(hero), detail)
        y = hero.bottom + metrics.gap
        left, right = metrics.columns(RectSpec(content.x, y, content.width, row_height), (0.53, 0.47))
        generations = self._draw_dashboard_panel(left, accent=palette.info)
        self._pulse_generations_content(self._panel_stack(generations), detail)
        evidence = self._draw_dashboard_panel(right, accent=palette.accent)
        self._pulse_evidence_content(self._panel_stack(evidence), detail)
        if detail.issues:
            issues = self._draw_dashboard_panel(
                RectSpec(content.x, y + row_height + metrics.gap, content.width, issue_height), accent=palette.danger
            )
            self._pulse_issues_content(self._panel_stack(issues), detail)

    def _draw_evolution_fitness_chart(self, panel, detail):
        metrics = self.game.layout
        stack = self._panel_stack(panel)
        stack.line(self.tr("evolution_score_range"), metrics.font_normal, self.game.palette.text, heading=True)
        stack.space()
        chart = pg.Rect(stack.x, stack.y, stack.width, max(1, panel.bottom - metrics.margin - stack.y))
        rows = detail.generations
        if len(rows) < 2:
            self.game.draw_text(self.tr("evolution_insufficient_history"), metrics.font_small, chart.centerx, chart.centery, self.game.palette.muted)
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
        stack = self._panel_stack(panel)
        stack.line(self.tr("evolution_generated_decks"), metrics.font_normal, self.game.palette.text, heading=True)
        filter_name = self.tr("evolution_filter_all") if self.evolution_generation_filter is None else self.tr("evolution_filter_generation", number=self.evolution_generation_filter)
        stack.line(self.tr("evolution_decks_stored", count=len(decks), filter=filter_name), metrics.font_caption, self.game.palette.muted)
        stack.space()
        view = RectSpec(stack.x, stack.y, stack.width, max(1, panel.bottom - metrics.margin - stack.y))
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
            pg.draw.rect(self.game.display, self.game.palette.selected if chosen else self.game.palette.border, pg.Rect(rect.x, rect.y, rect.width, rect.height), BORDER_SELECTED if chosen else BORDER_HAIRLINE, border_radius=RADIUS_SM)
            self.game.draw_text_left(deck.name, metrics.font_caption, rect.x + metrics.gap, rect.center[1], self.game.palette.text, rect.width * 65 // 100)
            score = self.tr("evolution_unscored") if deck.relative_fitness is None else self.tr("evolution_relative", score=f"{deck.relative_fitness:+.1f}")
            self.game.draw_text_left(score, metrics.font_caption, rect.x + rect.width * 66 // 100, rect.center[1], self.game.palette.success if (deck.relative_fitness or 0) >= 0 else self.game.palette.danger, rect.width * 32 // 100)
        self.game.display.set_clip(old_clip)

    def _draw_evolution_composition_panel(self, panel, selected):
        metrics = self.game.layout
        palette = self.game.palette
        stack = self._panel_stack(panel)
        stack.line(self.tr("evolution_selected_composition"), metrics.font_normal, palette.text, heading=True)
        if selected is None:
            stack.space()
            stack.line(self.tr("evolution_no_deck_selected"), metrics.font_small, palette.muted)
            return
        stack.line(self.tr("evolution_selected_detail", name=selected.name, generation=selected.generation), metrics.font_caption, palette.muted)
        stack.space()
        if not selected.cards:
            stack.wrapped(
                self.tr("evolution_no_composition"),
                metrics.font_small, palette.danger,
            )
            return
        for card in selected.cards:
            stack.block(max(24, metrics.font_small + 7), lambda row, card=card: self._draw_counter_card_chip(row, card))
            stack.space(max(4, metrics.gap // 2))

    def _draw_evolution_population(self, content, detail, selected):
        metrics = self.game.layout
        chart_height = 260
        chart_panel = self._draw_dashboard_panel(RectSpec(content.x, content.y, content.width, chart_height), accent=self.game.palette.info)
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

    def _evolution_matchups_content(self, stack, detail, selected):
        metrics = self.game.layout
        palette = self.game.palette
        stack.line(self.tr("evolution_local_matchups"), metrics.font_normal, palette.text, heading=True)
        stack.line(self.tr("evolution_selected", name=selected.name if selected else self.tr("evolution_none")), metrics.font_small, palette.muted)
        stack.space()
        rows = detail.deck_matchups(selected.deck_id if selected else None)
        if not rows:
            stack.line(self.tr("evolution_no_pairings"), metrics.font_small, palette.muted)
        for row in rows:
            stack.block(max(38, metrics.target_height - 4), lambda rect, row=row: self._draw_matchup_score_row(rect, row))
            stack.space(metrics.gap // 3)
        stack.space()
        stack.wrapped(
            self.tr("evolution_matchup_note"),
            metrics.font_small, palette.accent, max_lines=4,
        )

    def _draw_matchup_score_row(self, rect, row):
        metrics = self.game.layout
        palette = self.game.palette
        pg.draw.rect(self.game.display, palette.panel_alt, rect, border_radius=RADIUS_SM)
        self.game.draw_text_left(row.opponent_name, metrics.font_small, rect.x + metrics.gap, rect.centery, palette.text, rect.width * 65 // 100)
        color = palette.success if row.relative_score >= 0 else palette.danger
        self.game.draw_text_left(self.tr("evolution_relative_fitness", score=f"{row.relative_score:+.1f}"), metrics.font_small, rect.x + rect.width * 66 // 100, rect.centery, color, rect.width * 32 // 100)

    def _draw_evolution_matchups(self, content, detail, selected):
        panel = self._draw_dashboard_panel(content, accent=self.game.palette.accent)
        self._evolution_matchups_content(self._panel_stack(panel), detail, selected)

    def _evolution_composition_content(self, stack, detail):
        metrics = self.game.layout
        palette = self.game.palette
        stack.line(self.tr("evolution_card_adoption"), metrics.font_normal, palette.text, heading=True)
        stack.space()
        if not detail.card_signals:
            stack.wrapped(
                self.tr("evolution_no_compositions"),
                metrics.font_small, palette.danger,
            )
            return
        for signal in detail.card_signals:
            stack.block(
                self.game.text_height(metrics.font_caption) + 2 + self.SIGNAL_BAR_HEIGHT,
                lambda rect, signal=signal: self._draw_card_signal(rect, signal),
            )
            stack.space(metrics.gap // 2)

    SIGNAL_BAR_HEIGHT = 6

    def _draw_card_signal(self, rect, signal):
        metrics = self.game.layout
        palette = self.game.palette
        first = signal.first_presence / max(1, signal.first_total)
        final = signal.final_presence / max(1, signal.final_total)
        middle = rect.y + self.game.text_height(metrics.font_caption) / 2
        width = rect.width
        self.game.draw_text_left(signal.name, metrics.font_caption, rect.x, middle, palette.text, width * 28 // 100)
        self.game.draw_text_left(self.tr("evolution_signal_decks", first=signal.first_presence, first_total=signal.first_total, final=signal.final_presence, final_total=signal.final_total), metrics.font_caption, rect.x + width * 30 // 100, middle, palette.muted, width * 38 // 100)
        self.game.draw_text_left(self.tr("evolution_signal_copies", first=f"{signal.first_mean_copies_when_present:.2f}", final=f"{signal.final_mean_copies_when_present:.2f}"), metrics.font_caption, rect.x + width * 68 // 100, middle, palette.accent, width * 32 // 100)
        bar = pg.Rect(rect.x + width * 30 // 100, rect.bottom - self.SIGNAL_BAR_HEIGHT, width * 35 // 100, self.SIGNAL_BAR_HEIGHT)
        self._draw_dashboard_bar(bar, final, palette.success if final >= first else palette.danger)

    def _draw_evolution_composition(self, content, detail, selected):
        panel = self._draw_dashboard_panel(content, accent=self.game.palette.info)
        self._evolution_composition_content(self._panel_stack(panel), detail)

    def _research_groups(self):
        palette = self.game.palette
        return (
            (self.tr("research_arena_title"), palette.success, tuple(self.tr(f"research_arena_{n}") for n in range(1, 6))),
            (self.tr("research_notebook_title"), palette.accent, tuple(self.tr(f"research_notebook_{n}") for n in range(1, 6))),
            (self.tr("research_missing_title"), palette.danger, tuple(self.tr(f"research_missing_{n}") for n in range(1, 6))),
        )

    def _research_group_content(self, stack, title, color, rows):
        metrics = self.game.layout
        stack.line(title, metrics.font_small, color, heading=True)
        stack.space()
        for row in rows:
            stack.line(f"■  {row}", metrics.font_caption, self.game.palette.text)
            stack.space(metrics.gap // 2)

    def _research_widths(self, width):
        """Widths of the three research panels: side by side on a wide page, stacked on a narrow one."""
        if width >= 850:
            return [column.width for column in self.game.layout.columns(RectSpec(0, 0, width, 1), (0.34, 0.33, 0.33))]
        return [width] * 3

    def _research_height(self, width):
        heights = [
            self._measured_height(self._research_group_content, panel_width, title, color, rows)
            for panel_width, (title, color, rows) in zip(self._research_widths(width), self._research_groups())
        ]
        return max(heights) if width >= 850 else sum(heights) + self.game.layout.gap * 2

    def _draw_evolution_research(self, content, detail):
        metrics = self.game.layout
        groups = self._research_groups()
        widths = self._research_widths(content.width)
        heights = [
            self._measured_height(self._research_group_content, panel_width, *group)
            for panel_width, group in zip(widths, groups)
        ]
        if content.width >= 850:
            specs = metrics.columns(RectSpec(content.x, content.y, content.width, max(heights)), (0.34, 0.33, 0.33))
        else:
            specs, y = [], content.y
            for height in heights:
                specs.append(RectSpec(content.x, y, content.width, height))
                y += height + metrics.gap
        for spec, group in zip(specs, groups):
            panel = self._draw_dashboard_panel(spec, accent=group[1])
            self._research_group_content(self._panel_stack(panel), *group)

    def _draw_evolution_dashboard(self, telemetry, detail):
        self.draw_background()
        if detail is None:
            self._draw_mission_placeholder(telemetry, self._dashboard_kind())
            return
        pages = self._dashboard_pages()
        self.dashboard_page %= len(pages)
        title = pages[self.dashboard_page]
        completed = self._dashboard_results_are_completed()
        self.draw_title(
            f"{self.tr('evolution_title')} · {title}",
            (
                self.tr("evolution_completed_run", id=detail.training_id)
                if completed
                else self.tr("evolution_partial_run", id=detail.training_id, status=self._status_display_label(telemetry.status).upper())
            ),
        )
        compact = self.game.DISPLAY_W < 1050
        metrics = self.game.layout
        width = evolution_dashboard_layout(metrics, content_height=0).content.width
        selected = self._evolution_selected(detail)
        hero, row, issues = self._overview_heights(detail, width)
        heights = (
            hero + row + issues + metrics.gap * (2 + bool(issues)),
            1180 if compact else 900,
            self._measured_height(self._evolution_matchups_content, width, detail, selected),
            self._measured_height(self._evolution_composition_content, width, detail),
            self._research_height(width),
        )
        layout = evolution_dashboard_layout(
            self.game.layout,
            content_height=heights[self.dashboard_page],
            scroll=self.dashboard_scroll,
        )
        self.dashboard_max_scroll = layout.max_scroll
        self.dashboard_scroll = min(self.dashboard_scroll, layout.max_scroll)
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
