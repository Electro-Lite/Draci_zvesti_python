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
from py_game.theme import BORDER_HAIRLINE, BORDER_SELECTED, RADIUS_SM, RADIUS_TRACK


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
                    elif button.key == "help":
                        self._show_help()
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
            elif button.key == "help":
                self._show_help()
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
                self.tr("counter_run_source", name=selected.deck.name),
            )
        )

    def _matchup_side_colors(self):
        palette = self.game.palette
        return palette.info, palette.rival, palette.neutral

    @staticmethod
    def _counter_card_color(color, palette):
        return {
            "Red": palette.danger,
            "Blue": palette.info,
            "Black": palette.violet,
            "Green": palette.success,
        }.get(color, palette.muted)

    def _draw_mission_footer(self, footer, *, focused=True, allow_adopt=False):
        labels = [("back", self.tr("training_back_runs")), ("help", self.tr("help_button"))]
        if self._can_stop_dashboard_job():
            labels.append(("stop", self.tr("training_stop")))
        if allow_adopt and self._dashboard_results_are_completed():
            labels.append(("adopt", self.tr("training_adopt_selected")))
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

    def _counter_deck_content(self, stack, *, title, deck, accent, provenance, comparison=()):
        metrics = self.game.layout
        palette = self.game.palette
        stack.line(title, max(15, metrics.font_normal - 3), palette.text, heading=True)
        stack.line(deck.name, metrics.font_normal, accent)
        stack.line(self.tr("counter_cards_distinct", total=deck.total_cards, distinct=deck.distinct_cards), metrics.font_caption, palette.muted)
        stack.line(provenance, metrics.font_caption, palette.muted)
        stack.space(metrics.gap * 2)
        if not deck.cards:
            stack.wrapped(
                self.tr("counter_composition_missing"),
                metrics.font_small,
                palette.danger,
            )
        else:
            for card in deck.cards:
                stack.block(
                    max(24, metrics.font_small + 7),
                    lambda row, card=card: self._draw_counter_card_chip(row, card),
                )
                stack.space(max(4, metrics.gap // 2))
        if comparison:
            stack.space()
            stack.rule(palette.border)
            stack.space()
            stack.line(self.tr("counter_composition_comparison"), metrics.font_caption, palette.accent)
            for line in comparison:
                stack.line(line, metrics.font_caption, palette.muted)

    def _draw_counter_card_chip(self, row, card):
        metrics = self.game.layout
        palette = self.game.palette
        pg.draw.rect(self.game.display, palette.panel_alt, row, border_radius=RADIUS_SM)
        color = self._counter_card_color(card.color, palette)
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
            palette.text,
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

    def _draw_counter_deck_panel(self, spec, **content):
        panel = self._draw_dashboard_panel(spec, accent=content["accent"])
        self._counter_deck_content(self._panel_stack(panel), **content)

    def _counter_result_bar(self, stack, candidate):
        metrics = self.game.layout
        palette = self.game.palette
        segments = counter_bar_segments(candidate)
        colors = {
            "counter": palette.success,
            "draw": palette.neutral,
            "subject": palette.danger,
        }
        stack.block(
            max(22, metrics.target_height // 2),
            lambda bar: self._draw_counter_bar(bar, segments, colors),
        )
        external = [segment for segment in segments if not segment.inline_label]
        if external:
            labels = {
                "counter": self.tr("counter_label_counter"),
                "draw": self.tr("result_draw"),
                "subject": self.tr("counter_label_subject"),
            }
            stack.space(metrics.gap // 2)
            stack.cells(
                [(f"{labels[segment.key]} {segment.ratio * 100:.1f}%", colors[segment.key]) for segment in external],
                metrics.font_caption,
            )

    def _draw_counter_bar(self, bar, segments, colors):
        palette = self.game.palette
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
                        self.game.layout.font_caption,
                        segment_rect.centerx,
                        segment_rect.centery,
                        palette.background,
                    )
            cursor += segment_width
        pg.draw.rect(self.game.display, palette.border, bar, BORDER_HAIRLINE, border_radius=RADIUS_SM)

    def _counter_result_content(self, stack, detail, selected, run_identity):
        metrics = self.game.layout
        palette = self.game.palette
        stack.line(self.tr("counter_head_to_head"), max(15, metrics.font_normal - 3), palette.text, heading=True)
        stack.line(self.tr("counter_run", identity=run_identity), metrics.font_caption, palette.muted)
        stack.space()
        if selected is None:
            stack.line(self.tr("counter_none_evaluated"), metrics.font_normal, palette.accent)
            stack.wrapped(
                self.tr("counter_first_set"),
                metrics.font_small,
                palette.muted,
            )
        elif not selected.valid:
            stack.line(selected.deck.name, metrics.font_normal, palette.text)
            stack.wrapped(self.tr("counter_result_unavailable_issue", issue=self.translate(selected.issue)), metrics.font_small, palette.danger)
        else:
            rate = selected.counter_win_rate
            stack.line(self.tr("counter_win_rate", rate=f"{rate * 100:.1f}", deck=detail.subject.name), metrics.font_normal, palette.accent)
            stack.line(
                self.tr("counter_games_line", deck=selected.deck.name, games=f"{selected.games:,}"),
                metrics.font_caption,
                palette.muted,
            )
            if selected.exploratory:
                stack.line(self.tr("results_small_sample"), metrics.font_caption, palette.danger)
            stack.line(
                self.tr("counter_tally", counter=selected.counter_wins, draws=selected.draws, subject=detail.subject.name, subject_wins=selected.subject_wins),
                metrics.font_caption,
                palette.text,
            )
            stack.space(metrics.gap // 2)
            self._counter_result_bar(stack, selected)
        stack.space()
        stack.rule(palette.border)
        stack.space()
        workload = detail.workload
        stack.line(self.tr("training_run_depth"), metrics.font_normal, palette.text, heading=True)
        stack.space()
        if workload is None:
            return
        controller_games = workload.controller_population_size ** 2
        facts = (
            (
                self.tr("training_counter_generations"),
                f"{workload.completed_counter_generations} / {workload.requested_counter_generations}",
            ),
            (
                self.tr("training_controller_generations"),
                f"~{workload.completed_controller_generations_estimate} / {workload.requested_controller_generations}",
            ),
            (
                self.tr("training_controller_populations"),
                self.tr("counter_value_populations", size=workload.controller_population_size, games=controller_games),
            ),
            (
                self.tr("counter_fact_candidates"),
                self.tr("counter_value_candidates", actual=workload.final_candidate_count, configured=workload.builder_population_size),
            ),
            (
                self.tr("counter_fact_validation"),
                self.tr("counter_value_validation", recorded=f"{workload.recorded_validation_games:,}", planned=f"{workload.planned_validation_games:,}"),
            ),
            (
                self.tr("training_controller_learning"),
                f"~{workload.completed_learning_games_estimate:,} / ~{workload.planned_learning_games:,}",
            ),
            (
                self.tr("counter_fact_simulations"),
                f"~{workload.completed_total_estimate:,} / ~{workload.planned_total_games:,}",
            ),
        )
        for label, value in facts:
            stack.row(
                label, value,
                metrics.font_caption, metrics.font_caption,
                palette.muted, palette.text,
                split=0.40, min_height=max(22, metrics.font_small + 3),
            )
        pooled_total = (
            detail.pooled_counter_wins
            + detail.pooled_draws
            + detail.pooled_subject_wins
        )
        if pooled_total:
            stack.space(metrics.gap // 2)
            stack.line(
                self.tr("counter_pooled", counter=detail.pooled_counter_wins, draws=detail.pooled_draws, subject=detail.pooled_subject_wins),
                metrics.font_caption,
                palette.muted,
            )

    def _draw_counter_result_panel(self, spec, detail, selected, run_identity):
        panel = self._draw_dashboard_panel(spec, accent=self.game.palette.accent)
        self._counter_result_content(self._panel_stack(panel), detail, selected, run_identity)

    def _draw_counter_candidates_panel(self, spec, detail, selected):
        panel = self._draw_dashboard_panel(spec, accent=self.game.palette.success)
        metrics = self.game.layout
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        y = panel.y + metrics.margin
        self.game.draw_text_left(
            self.tr("counter_candidates_title"),
            max(15, metrics.font_normal - 3),
            x,
            y,
            self.game.palette.text,
            width,
            heading=True,
        )
        y += metrics.font_normal + metrics.gap
        list_view = RectSpec(
            x,
            y,
            width,
            max(1, panel.bottom - metrics.margin - y),
        )
        self.counter_candidate_viewport = list_view
        self.counter_candidate_rects = []
        self.counter_candidate_keys = tuple(item.key for item in detail.candidates)
        if not detail.candidates:
            self.game.draw_text(
                self.tr("counter_no_candidates"),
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
                BORDER_SELECTED if selected_row else BORDER_HAIRLINE,
                border_radius=RADIUS_SM,
            )
            self.game.draw_text_left(
                candidate.deck.name,
                metrics.font_caption,
                rect.x + metrics.gap,
                rect.center[1],
                self.game.palette.text,
                rect.width * 55 // 100,
            )
            rate = (
                self.tr("counter_candidate_rate", rate=f"{candidate.counter_win_rate * 100:.1f}", games=f"{candidate.games:,}")
                if candidate.counter_win_rate is not None
                else self.tr("counter_result_unavailable")
            )
            self.game.draw_text_left(
                rate,
                metrics.font_caption,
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
                border_radius=RADIUS_TRACK,
            )

    def _draw_counter_dashboard(self, telemetry, detail):
        self.draw_background()
        item = self.dashboard_item
        self.draw_title(self.tr("counter_results_title"), self._run_status_line(item, telemetry))
        if isinstance(item, TrainingRunSummary):
            run_identity = f"{item.run_id} · {item.title}"
        else:
            request = getattr(item, "request", None) or {}
            run_identity = str(
                request.get("run_label")
                or getattr(item, "job_id", self.tr("training_run_default"))
            )
        selected = self._counter_selected(detail)
        if detail is not None:
            absent = (
                max(0, detail.subject.total_cards - selected.shared_cards)
                if selected is not None
                else detail.subject.total_cards
            )
            comparison = (
                (
                    self.tr("counter_shares", count=selected.shared_cards),
                    self.tr("counter_absent", count=absent),
                )
                if selected is not None
                else (self.tr("counter_no_comparison"),)
            )
            counter_deck = (
                selected.deck
                if selected is not None
                else CounterDeckSnapshot("", self.tr("counter_none_selected"), ())
            )
            subject_panel = dict(
                title=self.tr("counter_your_deck"),
                deck=detail.subject,
                accent=self.game.palette.info,
                provenance=self.tr("counter_saved_snapshot"),
                comparison=comparison,
            )
            counter_panel = dict(
                title=self.tr("counter_selected_counter"),
                deck=counter_deck,
                accent=self.game.palette.accent,
                provenance=self.tr("counter_generated_snapshot"),
            )
            contents = {
                "subject": lambda width: self._measured_height(self._counter_deck_content, width, **subject_panel),
                "result": lambda width: self._measured_height(self._counter_result_content, width, detail, selected, run_identity),
                "counter": lambda width: self._measured_height(self._counter_deck_content, width, **counter_panel),
            }
        layout = counter_dashboard_layout(
            self.game.layout,
            measure=lambda name, width: contents[name](width) if detail is not None else 0,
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
            self._draw_empty_insights(layout.viewport, self.tr("counter_loading"))
        else:
            self._draw_counter_deck_panel(layout.subject, **subject_panel)
            self._draw_counter_result_panel(layout.result, detail, selected, run_identity)
            self._draw_counter_candidates_panel(layout.candidates, detail, selected)
            self._draw_counter_deck_panel(layout.counter, **counter_panel)
        self.game.display.set_clip(None)
        self._draw_dashboard_scrollbar(layout.viewport)
        self._draw_mission_footer(
            layout.footer,
            focused=self.counter_focus == "footer",
            allow_adopt=selected is not None,
        )
