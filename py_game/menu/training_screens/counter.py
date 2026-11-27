"""The counter-deck results screen."""

from __future__ import annotations

import pygame as pg

from py_game.counter_presentation import (
    CounterDeckSnapshot,
    CounterPresentation,
    counter_bar_segments,
)
from py_game.deck_adoption import AdoptableDeck
from py_game.training_service import TrainingRunSummary
from py_game.ui.layout import RectSpec
from py_game.ui.counter_dashboard import counter_dashboard_layout
from py_game.ui.widgets import Button
from py_game.theme import BORDER, BORDER_HAIRLINE, RADIUS_SM


class CounterScreen:
    """Methods for the counter-deck results screen."""

    def _check_counter_dashboard_input(self):
        if self.game.BACK_KEY:
            self.view = "runs"
            self.dashboard_item = None
            return
        scroll_step = max(48, self.game.layout.target_height)
        for event in self.game.events:
            if event.type != pg.KEYDOWN:
                continue
            if event.key == pg.K_TAB:
                self.counter_focus = (
                    "footer" if self.counter_focus == "candidates" else "candidates"
                )
            elif event.key == pg.K_PAGEUP:
                self.dashboard_scroll -= max(scroll_step, self.game.DISPLAY_H // 2)
            elif event.key == pg.K_PAGEDOWN:
                self.dashboard_scroll += max(scroll_step, self.game.DISPLAY_H // 2)
            elif event.key == pg.K_HOME:
                self.dashboard_scroll = 0
            elif event.key == pg.K_END:
                self.dashboard_scroll = self.dashboard_max_scroll

        if self.game.mouse_wheel:
            if (
                self.counter_candidate_viewport is not None
                and self.counter_candidate_viewport.contains(self.game.mouse_position)
            ):
                max_start = max(
                    0,
                    len(self.counter_candidate_keys) - self.counter_candidate_capacity,
                )
                self.counter_candidate_scroll = max(
                    0,
                    min(
                        max_start,
                        self.counter_candidate_scroll - self.game.mouse_wheel,
                    ),
                )
            else:
                self.dashboard_scroll -= self.game.mouse_wheel * scroll_step

        if self.counter_focus == "candidates" and self.counter_candidate_keys:
            try:
                index = self.counter_candidate_keys.index(self.counter_candidate_key)
            except ValueError:
                index = 0
            if self.game.UP_KEY:
                index = max(0, index - 1)
            elif self.game.DOWN_KEY:
                index = min(len(self.counter_candidate_keys) - 1, index + 1)
            self.counter_candidate_key = self.counter_candidate_keys[index]
            if index < self.counter_candidate_scroll:
                self.counter_candidate_scroll = index
            elif index >= self.counter_candidate_scroll + self.counter_candidate_capacity:
                self.counter_candidate_scroll = index - self.counter_candidate_capacity + 1
        elif self.counter_focus == "footer":
            if self.game.UP_KEY:
                self.dashboard_scroll -= scroll_step
            elif self.game.DOWN_KEY:
                self.dashboard_scroll += scroll_step
            if self.dashboard_buttons:
                if self.game.LEFT_KEY:
                    self.dashboard_action = (self.dashboard_action - 1) % len(
                        self.dashboard_buttons
                    )
                elif self.game.RIGHT_KEY:
                    self.dashboard_action = (self.dashboard_action + 1) % len(
                        self.dashboard_buttons
                    )

        self.dashboard_scroll = max(
            0, min(self.dashboard_scroll, self.dashboard_max_scroll)
        )
        if self.game.mouse_clicked:
            for key, rect in self.counter_candidate_rects:
                if rect.contains(self.game.mouse_position):
                    self.counter_candidate_key = key
                    self.counter_focus = "candidates"
                    return
            for index, button in enumerate(self.dashboard_buttons):
                if button.hit_test(self.game.mouse_position):
                    self.dashboard_action = index
                    if button.key == "back":
                        self.view = "runs"
                        self.dashboard_item = None
                    elif button.key == "stop":
                        self._stop_dashboard_job()
                    elif button.key == "adopt":
                        self._adopt_counter_selected()
                    return
        if (
            self.game.START_KEY
            and self.counter_focus == "footer"
            and self.dashboard_buttons
        ):
            button = self.dashboard_buttons[self.dashboard_action % len(self.dashboard_buttons)]
            if button.key == "back":
                self.view = "runs"
                self.dashboard_item = None
            elif button.key == "stop":
                self._stop_dashboard_job()
            elif button.key == "adopt":
                self._adopt_counter_selected()

    def _adopt_counter_selected(self):
        detail = (
            self.dashboard_insights.counter
            if self.dashboard_insights is not None
            else None
        )
        selected = self._counter_selected(detail)
        if selected is None:
            return
        card_ids = tuple(
            card.card_id
            for card in selected.deck.cards
            for _ in range(card.copies)
        )
        self._begin_adoption(
            AdoptableDeck(
                selected.deck.deck_id,
                selected.deck.name,
                card_ids,
                f"Counter run · {selected.deck.name}",
            )
        )

    @staticmethod
    def _matchup_side_colors():
        return (105, 172, 225), (226, 100, 103), (176, 164, 146)

    @staticmethod
    def _counter_card_color(color, palette):
        return {
            "Red": palette.danger,
            "Blue": (105, 172, 225),
            "Black": (190, 176, 215),
            "Green": palette.success,
        }.get(color, palette.muted)

    def _draw_mission_footer(self, footer, *, focused=True, allow_adopt=False):
        labels = [("back", "Back to runs")]
        if self._can_stop_dashboard_job():
            labels.append(("stop", "Stop training"))
        if allow_adopt and self._dashboard_results_are_completed():
            labels.append(("adopt", "Adopt selected deck"))
        gap = self.game.layout.gap
        label_font = pg.font.Font(self.game.font_name, self.game.layout.font_normal)
        widest_label = max(label_font.size(label)[0] for _key, label in labels)
        button_width = min(
            max(260, widest_label + gap * 3),
            (footer.width - gap * (len(labels) - 1)) // len(labels),
        )
        self.dashboard_buttons = []
        for index, (key, label) in enumerate(labels):
            rect = RectSpec(
                footer.x + index * (button_width + gap),
                footer.y,
                button_width,
                footer.height,
            )
            self.dashboard_buttons.append(
                Button(
                    key,
                    label,
                    rect,
                    selected=focused and index == self.dashboard_action,
                    hovered=rect.contains(self.game.mouse_position),
                )
            )
        if self.dashboard_buttons:
            self.dashboard_action %= len(self.dashboard_buttons)
            for index, button in enumerate(self.dashboard_buttons):
                button.selected = focused and index == self.dashboard_action
        self.draw_buttons(self.dashboard_buttons)

    def _counter_selected(self, detail: CounterPresentation | None):
        if detail is None or not detail.candidates:
            self.counter_candidate_key = None
            return None
        selected = detail.candidate(self.counter_candidate_key)
        if selected is None:
            self.counter_candidate_key = detail.default_candidate_key
            selected = detail.candidate(self.counter_candidate_key)
        if selected is None:
            selected = detail.candidates[0]
            self.counter_candidate_key = selected.key
        return selected

    def _draw_counter_deck_panel(
        self,
        spec,
        *,
        title,
        deck,
        accent,
        provenance,
        comparison=(),
    ):
        panel = self._draw_dashboard_panel(spec, accent=accent)
        metrics = self.game.layout
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        y = panel.y + metrics.margin
        self.game.draw_text_left(
            title,
            max(15, metrics.font_normal - 3),
            x,
            y,
            self.game.palette.text,
            width,
            heading=True,
        )
        y += metrics.font_normal
        self.game.draw_text_left(
            deck.name,
            metrics.font_normal,
            x,
            y,
            accent,
            width,
        )
        y += metrics.font_normal
        self.game.draw_text_left(
            f"{deck.total_cards} cards · {deck.distinct_cards} distinct",
            max(9, metrics.font_small - 3),
            x,
            y,
            self.game.palette.muted,
            width,
        )
        y += metrics.font_small
        self.game.draw_text_left(
            provenance,
            max(9, metrics.font_small - 4),
            x,
            y,
            self.game.palette.muted,
            width,
        )
        y += metrics.font_small + metrics.gap * 2
        if not deck.cards:
            self._draw_wrapped_text(
                "Saved composition is unavailable. No current database deck has been substituted.",
                metrics.font_small,
                x,
                y,
                width,
                max_lines=3,
                color=self.game.palette.danger,
            )
            y += metrics.font_small * 3 + metrics.gap
        else:
            row_height = max(24, metrics.font_small + 7)
            for card in deck.cards:
                row = pg.Rect(x, y, width, row_height)
                pg.draw.rect(
                    self.game.display,
                    self.game.palette.panel_alt,
                    row,
                    border_radius=RADIUS_SM,
                )
                color = self._counter_card_color(card.color, self.game.palette)
                pg.draw.rect(
                    self.game.display,
                    color,
                    (row.x, row.y, max(5, metrics.gap // 2), row.height),
                    border_radius=RADIUS_SM,
                )
                self.game.draw_text_left(
                    card.name,
                    metrics.font_small,
                    row.x + metrics.gap,
                    row.centery,
                    self.game.palette.text,
                    max(1, row.width - metrics.gap * 5),
                )
                self.game.draw_text_left(
                    f"×{card.copies}",
                    metrics.font_small,
                    row.right - metrics.gap * 3,
                    row.centery,
                    color,
                    metrics.gap * 3,
                )
                y += row_height + max(4, metrics.gap // 2)
        if comparison:
            y += metrics.gap
            pg.draw.line(
                self.game.display,
                self.game.palette.border,
                (x, y),
                (panel.right - metrics.margin, y),
            )
            y += metrics.gap * 2
            self.game.draw_text_left(
                "COMPOSITION COMPARISON",
                max(10, metrics.font_small - 2),
                x,
                y,
                self.game.palette.accent,
                width,
            )
            y += metrics.font_normal
            for line in comparison:
                self.game.draw_text_left(
                    line,
                    max(9, metrics.font_small - 3),
                    x,
                    y,
                    self.game.palette.muted,
                    width,
                )
                y += metrics.font_normal

    def _draw_counter_result_bar(self, panel, candidate, y):
        metrics = self.game.layout
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        segments = counter_bar_segments(candidate)
        colors = {
            "counter": self.game.palette.success,
            "draw": (176, 164, 146),
            "subject": self.game.palette.danger,
        }
        bar = pg.Rect(x, y, width, max(22, metrics.target_height // 2))
        cursor = bar.x
        for index, segment in enumerate(segments):
            segment_width = (
                bar.right - cursor
                if index == len(segments) - 1
                else round(bar.width * segment.ratio)
            )
            if segment_width > 0:
                segment_rect = pg.Rect(cursor, bar.y, segment_width, bar.height)
                pg.draw.rect(self.game.display, colors[segment.key], segment_rect)
                if segment.inline_label:
                    self.game.draw_text(
                        f"{segment.ratio * 100:.1f}%",
                        max(9, metrics.font_small - 4),
                        segment_rect.centerx,
                        segment_rect.centery,
                        self.game.palette.background,
                    )
            cursor += segment_width
        pg.draw.rect(self.game.display, self.game.palette.border, bar, BORDER_HAIRLINE, border_radius=RADIUS_SM)
        external = [segment for segment in segments if not segment.inline_label]
        if external:
            labels = {
                "counter": "Counter",
                "draw": "Draw",
                "subject": "Selected deck",
            }
            slot = width // len(external)
            for index, segment in enumerate(external):
                self.game.draw_text_left(
                    f"{labels[segment.key]} {segment.ratio * 100:.1f}%",
                    max(9, metrics.font_small - 4),
                    x + index * slot,
                    bar.bottom + metrics.font_small,
                    colors[segment.key],
                    slot,
                )
        return bar.bottom + (metrics.font_normal if external else metrics.gap)

    def _draw_counter_result_panel(
        self, spec, detail, selected, telemetry, run_identity
    ):
        panel = self._draw_dashboard_panel(spec, accent=self.game.palette.accent)
        metrics = self.game.layout
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        y = panel.y + metrics.margin
        self.game.draw_text_left(
            "HEAD-TO-HEAD RESULT",
            max(15, metrics.font_normal - 3),
            x,
            y,
            self.game.palette.text,
            width,
            heading=True,
        )
        y += metrics.font_normal
        self.game.draw_text_left(
            f"Run · {run_identity}",
            max(9, metrics.font_small - 4),
            x,
            y,
            self.game.palette.muted,
            width,
        )
        y += metrics.font_small + metrics.gap
        if selected is None:
            self.game.draw_text_left(
                "No counter decks evaluated yet",
                metrics.font_normal,
                x,
                y,
                self.game.palette.accent,
                width,
            )
            y += metrics.font_normal
            self._draw_wrapped_text(
                "The first genuine candidate set appears after a counter generation completes.",
                metrics.font_small,
                x,
                y,
                width,
                max_lines=3,
                color=self.game.palette.muted,
            )
            y += metrics.font_small * 3 + metrics.gap
        elif not selected.valid:
            self.game.draw_text_left(
                selected.deck.name,
                metrics.font_normal,
                x,
                y,
                self.game.palette.text,
                width,
            )
            y += metrics.font_normal
            self._draw_wrapped_text(
                f"Result unavailable: {selected.issue}",
                metrics.font_small,
                x,
                y,
                width,
                max_lines=3,
                color=self.game.palette.danger,
            )
            y += metrics.font_small * 3 + metrics.gap
        else:
            rate = selected.counter_win_rate
            self.game.draw_text_left(
                f"Counter win rate {rate * 100:.1f}% · vs {detail.subject.name}",
                metrics.font_normal,
                x,
                y,
                self.game.palette.accent,
                width,
            )
            y += metrics.font_normal
            self.game.draw_text_left(
                f"{selected.deck.name} · {selected.games:,} seat-balanced games",
                max(10, metrics.font_small - 2),
                x,
                y,
                self.game.palette.muted,
                width,
            )
            y += metrics.font_normal
            if selected.exploratory:
                self._draw_wrapped_text(
                    "Exploratory sample · below 1,000-game comparison target",
                    max(10, metrics.font_small - 2),
                    x,
                    y,
                    width,
                    max_lines=2,
                    color=self.game.palette.danger,
                )
                y += metrics.font_small * 2
            self.game.draw_text_left(
                f"Counter {selected.counter_wins}  ·  Draws {selected.draws}  ·  {detail.subject.name} {selected.subject_wins}",
                max(9, metrics.font_small - 3),
                x,
                y,
                self.game.palette.text,
                width,
            )
            y += metrics.font_normal
            y = self._draw_counter_result_bar(panel, selected, y)
            self.game.draw_text_left(
                "This is the selected candidate's sample, not the pooled population.",
                max(9, metrics.font_small - 4),
                x,
                y,
                self.game.palette.muted,
                width,
            )
            y += metrics.font_normal

        pg.draw.line(
            self.game.display,
            self.game.palette.border,
            (x, y),
            (panel.right - metrics.margin, y),
        )
        y += metrics.gap * 2
        workload = detail.workload if detail is not None else None
        self.game.draw_text_left(
            "RUN DEPTH", metrics.font_normal, x, y, self.game.palette.text, width,
            heading=True,
        )
        y += metrics.font_normal + metrics.gap
        if workload is None:
            return
        controller_games = workload.controller_population_size ** 2
        facts = (
            (
                "Counter generations",
                f"{workload.completed_counter_generations} / {workload.requested_counter_generations}",
            ),
            (
                "Controller generations",
                f"~{workload.completed_controller_generations_estimate} / {workload.requested_controller_generations}",
            ),
            (
                "Controller populations",
                f"2 × {workload.controller_population_size} · ~{controller_games} learning games/gen",
            ),
            (
                "Final legal candidates",
                f"{workload.final_candidate_count} actual · {workload.builder_population_size} configured pop",
            ),
            (
                "Validation work",
                f"{workload.recorded_validation_games:,} recorded / {workload.planned_validation_games:,} planned",
            ),
            (
                "Controller learning",
                f"~{workload.completed_learning_games_estimate:,} / ~{workload.planned_learning_games:,}",
            ),
            (
                "Overall simulations",
                f"~{workload.completed_total_estimate:,} / ~{workload.planned_total_games:,}",
            ),
        )
        label_size = max(9, metrics.font_small - 6)
        value_size = max(10, metrics.font_small - 4)
        row_height = max(22, metrics.font_small + 3)
        for label, value in facts:
            self.game.draw_text_left(
                label,
                label_size,
                x,
                y,
                self.game.palette.muted,
                width * 38 // 100,
            )
            self.game.draw_text_left(
                value,
                value_size,
                x + width * 40 // 100,
                y,
                self.game.palette.text,
                width * 60 // 100,
            )
            y += row_height
        pooled_total = (
            detail.pooled_counter_wins
            + detail.pooled_draws
            + detail.pooled_subject_wins
        )
        if pooled_total:
            self.game.draw_text_left(
                f"Pooled final population: counters {detail.pooled_counter_wins}, draws {detail.pooled_draws}, subject {detail.pooled_subject_wins}",
                max(9, metrics.font_small - 5),
                x,
                y,
                self.game.palette.muted,
                width,
            )

    def _draw_counter_candidates_panel(self, spec, detail, selected):
        panel = self._draw_dashboard_panel(spec, accent=self.game.palette.success)
        metrics = self.game.layout
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        y = panel.y + metrics.margin
        self.game.draw_text_left(
            "FINAL-GENERATION COUNTER CANDIDATES",
            max(15, metrics.font_normal - 3),
            x,
            y,
            self.game.palette.text,
            width,
            heading=True,
        )
        y += metrics.font_normal
        self.game.draw_text_left(
            "Tab focuses footer · Up/Down selects · wheel scrolls this list",
            max(9, metrics.font_small - 4),
            x,
            y,
            self.game.palette.muted,
            width,
        )
        y += metrics.font_small + metrics.gap
        list_view = RectSpec(
            x,
            y,
            width,
            max(1, panel.bottom - metrics.margin * 2 - metrics.font_small * 2 - y),
        )
        self.counter_candidate_viewport = list_view
        self.counter_candidate_rects = []
        self.counter_candidate_keys = tuple(item.key for item in detail.candidates)
        if not detail.candidates:
            self.game.draw_text(
                "No legal candidates recorded yet",
                metrics.font_small,
                list_view.center[0],
                list_view.center[1],
                self.game.palette.muted,
            )
            self.counter_candidate_capacity = 1
            return
        row_height = max(42, metrics.target_height)
        row_gap = max(4, metrics.gap // 2)
        capacity = max(1, (list_view.height + row_gap) // (row_height + row_gap))
        self.counter_candidate_capacity = capacity
        max_start = max(0, len(detail.candidates) - capacity)
        self.counter_candidate_scroll = min(self.counter_candidate_scroll, max_start)
        visible = detail.candidates[
            self.counter_candidate_scroll : self.counter_candidate_scroll + capacity
        ]
        previous_clip = self.game.display.get_clip()
        list_clip = pg.Rect(list_view.x, list_view.y, list_view.width, list_view.height)
        self.game.display.set_clip(list_clip.clip(previous_clip))
        for offset, candidate in enumerate(visible):
            rect = RectSpec(
                list_view.x,
                list_view.y + offset * (row_height + row_gap),
                list_view.width - (6 if len(detail.candidates) > capacity else 0),
                row_height,
            )
            self.counter_candidate_rects.append((candidate.key, rect))
            selected_row = selected is not None and candidate.key == selected.key
            pg_rect = pg.Rect(rect.x, rect.y, rect.width, rect.height)
            pg.draw.rect(
                self.game.display,
                self.game.palette.panel_alt,
                pg_rect,
                border_radius=RADIUS_SM,
            )
            pg.draw.rect(
                self.game.display,
                self.game.palette.selected if selected_row else self.game.palette.border,
                pg_rect,
                BORDER if selected_row else BORDER_HAIRLINE,
                border_radius=RADIUS_SM,
            )
            self.game.draw_text_left(
                candidate.deck.name,
                max(10, metrics.font_small - 2),
                rect.x + metrics.gap,
                rect.center[1],
                self.game.palette.text,
                rect.width * 55 // 100,
            )
            rate = (
                f"{candidate.counter_win_rate * 100:.1f}% · {candidate.games:,} games"
                if candidate.counter_win_rate is not None
                else "Result unavailable"
            )
            self.game.draw_text_left(
                rate,
                max(9, metrics.font_small - 3),
                rect.x + rect.width * 57 // 100,
                rect.center[1],
                self.game.palette.accent if selected_row else self.game.palette.muted,
                rect.width * 41 // 100,
            )
        self.game.display.set_clip(previous_clip)
        if len(detail.candidates) > capacity:
            track = pg.Rect(list_view.right - 4, list_view.y, 4, list_view.height)
            thumb_height = max(24, round(track.height * capacity / len(detail.candidates)))
            travel = track.height - thumb_height
            top = track.y + round(travel * self.counter_candidate_scroll / max_start)
            pg.draw.rect(self.game.display, self.game.palette.disabled, track)
            pg.draw.rect(
                self.game.display,
                self.game.palette.success,
                (track.x, top, track.width, thumb_height),
                border_radius=2,
            )
        self._draw_wrapped_text(
            "Top-ranked among tested candidates is not universally superior; ranking a population adds selection bias.",
            max(9, metrics.font_small - 5),
            x,
            panel.bottom - metrics.margin - metrics.font_small * 2,
            width,
            max_lines=2,
            color=self.game.palette.muted,
        )

    def _draw_counter_dashboard(self, telemetry, detail):
        self.draw_background()
        item = self.dashboard_item
        status = str(getattr(item, "status", telemetry.status) or "pending").upper()
        progress = (
            f" · GEN {telemetry.generation}/{telemetry.total_generations}"
            if telemetry.total_generations > 0 and status == "RUNNING"
            else ""
        )
        self.draw_title(
            "Counter hunt / compositions first",
            f"Training Arena · {status}{progress}",
        )
        if isinstance(item, TrainingRunSummary):
            run_identity = f"{item.run_id} · {item.title}"
        else:
            request = getattr(item, "request", None) or {}
            run_identity = str(
                request.get("run_label")
                or getattr(item, "job_id", "Training run")
            )
        selected = self._counter_selected(detail)
        subject_rows = len(detail.subject.cards) if detail else 1
        counter_rows = len(selected.deck.cards) if selected else 1
        layout = counter_dashboard_layout(
            self.game.layout,
            subject_rows=subject_rows,
            counter_rows=counter_rows,
            scroll=self.dashboard_scroll,
        )
        self.dashboard_max_scroll = layout.max_scroll
        self.dashboard_scroll = min(self.dashboard_scroll, layout.max_scroll)
        self.game.display.set_clip(
            pg.Rect(
                layout.viewport.x,
                layout.viewport.y,
                layout.viewport.width,
                layout.viewport.height,
            )
        )
        if detail is None:
            self._draw_empty_insights(layout.viewport, "Loading counter evidence…")
        else:
            absent = (
                max(0, detail.subject.total_cards - selected.shared_cards)
                if selected is not None
                else detail.subject.total_cards
            )
            comparison = (
                (
                    f"Shares {selected.shared_cards} card copies",
                    f"{absent} selected-deck copies absent",
                )
                if selected is not None
                else ("No evaluated counter is available for comparison",)
            )
            self._draw_counter_deck_panel(
                layout.subject,
                title="YOUR SELECTED DECK",
                deck=detail.subject,
                accent=(105, 172, 225),
                provenance="saved training snapshot",
                comparison=comparison,
            )
            self._draw_counter_result_panel(
                layout.result, detail, selected, telemetry, run_identity
            )
            self._draw_counter_candidates_panel(
                layout.candidates, detail, selected
            )
            counter_deck = (
                selected.deck
                if selected is not None
                else CounterDeckSnapshot("", "No counter selected", ())
            )
            self._draw_counter_deck_panel(
                layout.counter,
                title="SELECTED COUNTER",
                deck=counter_deck,
                accent=self.game.palette.accent,
                provenance="generated snapshot",
            )
        self.game.display.set_clip(None)
        self._draw_dashboard_scrollbar(layout.viewport)
        self._draw_mission_footer(
            layout.footer,
            focused=self.counter_focus == "footer",
            allow_adopt=selected is not None,
        )
