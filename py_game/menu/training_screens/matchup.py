"""The fixed-deck matchup results screen."""

from __future__ import annotations

import pygame as pg

from py_game.counter_presentation import COMPARISON_TARGET
from py_game.ui.matchup_dashboard import matchup_dashboard_layout
from py_game.ui.stack import Stack
from py_game.theme import BORDER, BORDER_HAIRLINE, RADIUS, RADIUS_SM


class MatchupScreen:
    """Methods for the fixed-deck matchup results screen."""

    def _draw_matchup_deck(self, stack, deck, side, color):
        metrics = self.game.layout
        palette = self.game.palette
        stack.line(self.tr("matchup_deck_heading", side=side), metrics.font_small, color)
        stack.line(deck.name or deck.deck_id or self.tr("matchup_deck_default", side=side), metrics.font_normal, palette.text)
        stack.line(f"ID {deck.deck_id or self.tr('matchup_id_unavailable')}", metrics.font_caption, palette.muted)
        stack.space()
        if not deck.composition_available:
            stack.line(self.tr("matchup_composition_unavailable"), metrics.font_small, palette.danger)
            stack.space()
            return
        if not deck.cards:
            stack.line(self.tr("matchup_no_cards"), metrics.font_small, palette.muted)
            stack.space()
            return
        for card in deck.cards:
            stack.row(
                f"{card.copies}×  {card.name}", self.translate(card.color),
                metrics.font_small, metrics.font_caption,
                palette.text, self._counter_card_color(card.color, palette),
                split=0.70,
            )
        stack.space()

    def _matchup_decks_content(self, stack, detail, run_identity):
        metrics = self.game.layout
        palette = self.game.palette
        stack.line(self.tr("matchup_fixed_decks"), max(15, metrics.font_normal - 3), palette.text, heading=True)
        stack.line(run_identity, metrics.font_caption, palette.muted)
        stack.space()
        color_a, color_b, _ = self._matchup_side_colors()
        self._draw_matchup_deck(stack, detail.deck_a, "A", color_a)
        stack.rule(palette.border)
        stack.space()
        self._draw_matchup_deck(stack, detail.deck_b, "B", color_b)

    def _draw_matchup_decks_panel(self, spec, detail, run_identity):
        panel = self._draw_dashboard_panel(spec, accent=self._matchup_side_colors()[0])
        self._matchup_decks_content(self._panel_stack(panel), detail, run_identity)

    def _checkpoint_row_height(self):
        """Height of one checkpoint card: its title, the three counts and the outcome bar."""
        metrics = self.game.layout
        return (
            metrics.gap * 2
            + self.game.text_height(metrics.font_small)
            + self.game.text_height(self._checkpoint_label_size())
            + self._checkpoint_bar_height()
        )

    def _checkpoint_label_size(self):
        return self.game.layout.font_caption

    def _checkpoint_bar_height(self):
        return max(10, self.game.layout.target_height // 4)

    def _draw_matchup_checkpoint_card(self, rect, row, final):
        metrics = self.game.layout
        palette = self.game.palette
        color_a, color_b, draw_color = self._matchup_side_colors()
        pg.draw.rect(self.game.display, palette.panel_alt, rect, border_radius=RADIUS)
        pg.draw.rect(
            self.game.display,
            palette.accent if final else palette.border,
            rect,
            BORDER if final else BORDER_HAIRLINE,
            border_radius=RADIUS,
        )
        stack = Stack(self.game, rect.x + metrics.gap, rect.y + metrics.gap, rect.width - metrics.gap * 2)
        stack.line(self.tr("matchup_gen_games", generation=row.generation, games=row.games), metrics.font_small, palette.text)
        if not row.valid:
            stack.line(self.translate(row.issue), self._checkpoint_label_size(), palette.danger)
            return
        rates = row.rates
        stack.cells(
            (
                (f"A {row.deck_a_wins} · {rates[0] * 100:.1f}%", color_a),
                (self.tr("matchup_cell_draw", count=row.draws, rate=f"{rates[1] * 100:.1f}"), draw_color),
                (f"B {row.deck_b_wins} · {rates[2] * 100:.1f}%", color_b),
            ),
            self._checkpoint_label_size(),
        )
        bar = pg.Rect(stack.x, stack.y, stack.width, self._checkpoint_bar_height())
        cursor = bar.x
        for index, (ratio, color) in enumerate(zip(rates, (color_a, draw_color, color_b))):
            segment_width = bar.right - cursor if index == 2 else round(bar.width * ratio)
            if segment_width:
                pg.draw.rect(
                    self.game.display,
                    color,
                    (cursor, bar.y, segment_width, bar.height),
                )
            cursor += segment_width
        pg.draw.rect(self.game.display, palette.border, bar, BORDER_HAIRLINE, border_radius=RADIUS_SM)

    def _matchup_checkpoints_content(self, stack, detail):
        metrics = self.game.layout
        palette = self.game.palette
        stack.line(self.tr("matchup_checkpoints_title"), max(15, metrics.font_normal - 3), palette.text, heading=True)
        stack.space(metrics.gap * 2)
        if not detail.summary_available:
            stack.line(self.tr("matchup_evaluation_pending"), metrics.font_small, palette.accent)
            return
        if not detail.checkpoints:
            stack.line(self.tr("matchup_no_readable"), metrics.font_small, palette.danger)
            return
        for row in detail.checkpoints:
            stack.block(
                self._checkpoint_row_height(),
                lambda rect, row=row: self._draw_matchup_checkpoint_card(rect, row, row is detail.final_checkpoint),
            )
            stack.space()
        if detail.next_checkpoint_generation is not None:
            stack.line(
                self.tr("matchup_next_checkpoint", generation=detail.next_checkpoint_generation),
                self._checkpoint_label_size(),
                palette.accent,
            )

    def _draw_matchup_checkpoints_panel(self, spec, detail):
        panel = self._draw_dashboard_panel(spec, accent=self.game.palette.accent)
        self._matchup_checkpoints_content(self._panel_stack(panel), detail)

    def _matchup_reading_content(self, stack, detail):
        metrics = self.game.layout
        palette = self.game.palette
        color_a, color_b, draw_color = self._matchup_side_colors()
        stack.line(self.tr("matchup_final_reading"), metrics.font_normal, palette.text, heading=True)
        stack.space()
        final = detail.final_checkpoint
        if final is None:
            stack.line(self.tr("matchup_final_pending"), metrics.font_normal, palette.accent)
            stack.wrapped(
                self.tr("matchup_final_note"),
                metrics.font_caption,
                palette.muted,
            )
        else:
            rates = final.rates
            stack.line(self.tr("matchup_generation_games", generation=final.generation, games=final.games), metrics.font_caption, palette.muted)
            for label, color in (
                (self.tr("matchup_rate_a", rate=f"{rates[0] * 100:.1f}", wins=final.deck_a_wins, games=final.games), color_a),
                (self.tr("matchup_rate_b", rate=f"{rates[2] * 100:.1f}", wins=final.deck_b_wins, games=final.games), color_b),
                (self.tr("matchup_rate_draws", rate=f"{rates[1] * 100:.1f}", wins=final.draws, games=final.games), draw_color),
            ):
                stack.line(label, metrics.font_small, color)
            if final.games < COMPARISON_TARGET:
                stack.line(self.tr("results_small_sample"), metrics.font_caption, palette.danger)
            baseline = next(
                (row for row in detail.checkpoints if row.generation == 1 and row.valid),
                None,
            )
            if baseline is not None and baseline is not final:
                change = (rates[0] - baseline.rates[0]) * 100
                stack.line(self.tr("matchup_change", change=f"{change:+.1f}"), metrics.font_caption, color_a)
        stack.space()
        stack.rule(palette.border)
        stack.space()
        workload = detail.workload
        stack.line(self.tr("training_run_depth"), metrics.font_normal, palette.text, heading=True)
        stack.space()
        planned_checks = len(workload.planned_checkpoint_generations)
        facts = (
            (self.tr("training_controller_populations"), self.tr("matchup_fact_populations_value")),
            (self.tr("matchup_fact_genomes"), str(workload.population_size or self.tr("unavailable"))),
            (self.tr("matchup_fact_games_genome"), str(workload.games_per_genome_per_generation or self.tr("unavailable"))),
            (self.tr("matchup_fact_distinct"), f"~{workload.learning_games_per_generation:,}"),
            (self.tr("matchup_fact_complete"), f"{workload.completed_generations} / {workload.requested_generations}"),
            (self.tr("matchup_fact_plan"), f"{planned_checks} × {workload.games_per_checkpoint}"),
            (self.tr("matchup_fact_evidence"), self.tr("matchup_value_evidence", count=workload.recorded_checkpoints, games=f"{workload.recorded_evaluation_games:,}")),
            (self.tr("matchup_fact_learning_workload"), self.tr("matchup_value_planned_approx", count=f"{workload.planned_learning_games:,}")),
            (self.tr("matchup_fact_evaluation_workload"), self.tr("matchup_value_planned", count=f"{workload.planned_evaluation_games:,}")),
            (self.tr("matchup_fact_overall_workload"), self.tr("matchup_value_planned_approx", count=f"{workload.planned_total_games:,}")),
            (self.tr("matchup_fact_completed"), self.tr("matchup_value_games_approx", count=f"{workload.completed_total_estimate:,}")),
        )
        for label, value in facts:
            stack.row(
                label, value,
                metrics.font_caption, metrics.font_caption,
                palette.muted, palette.text,
                split=0.58, min_height=max(22, metrics.font_small + 3),
            )

    def _draw_matchup_reading_panel(self, spec, detail):
        panel = self._draw_dashboard_panel(spec, accent=self.game.palette.success)
        self._matchup_reading_content(self._panel_stack(panel), detail)

    def _draw_matchup_dashboard(self, telemetry, detail):
        self.draw_background()
        item = self.dashboard_item
        run_identity = getattr(item, "job_id", self.tr("training_run_default"))
        self.draw_title(self.tr("matchup_results_title"), self._run_status_line(item, telemetry))
        contents = {
            "decks": lambda width: self._measured_height(self._matchup_decks_content, width, detail, run_identity),
            "checkpoints": lambda width: self._measured_height(self._matchup_checkpoints_content, width, detail),
            "reading": lambda width: self._measured_height(self._matchup_reading_content, width, detail),
        }
        layout = matchup_dashboard_layout(
            self.game.layout,
            measure=lambda name, width: contents[name](width) if detail is not None else 0,
            scroll=self.dashboard_scroll,
        )
        self.dashboard_max_scroll = layout.max_scroll
        self.dashboard_scroll = min(self.dashboard_scroll, self.dashboard_max_scroll)
        self.game.display.set_clip(
            pg.Rect(
                layout.viewport.x,
                layout.viewport.y,
                layout.viewport.width,
                layout.viewport.height,
            )
        )
        if detail is None:
            self._draw_empty_insights(layout.viewport, self.tr("matchup_loading"))
        else:
            self._draw_matchup_decks_panel(layout.decks, detail, run_identity)
            self._draw_matchup_checkpoints_panel(layout.checkpoints, detail)
            self._draw_matchup_reading_panel(layout.reading, detail)
        self.game.display.set_clip(None)
        self._draw_dashboard_scrollbar(layout.viewport)
        self._draw_mission_footer(layout.footer)
