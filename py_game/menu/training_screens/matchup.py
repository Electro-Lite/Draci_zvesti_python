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
        stack.line(f"DECK {side}", metrics.font_small, color)
        stack.line(deck.name or deck.deck_id or f"Deck {side}", metrics.font_normal, palette.text)
        stack.line(f"ID {deck.deck_id or 'unavailable'}", max(10, metrics.font_small - 3), palette.muted)
        stack.space()
        if not deck.composition_available:
            stack.line("Composition unavailable", metrics.font_small, palette.danger)
            stack.space()
            return
        if not deck.cards:
            stack.line("No cards in the current saved deck", metrics.font_small, palette.muted)
            stack.space()
            return
        color_map = {
            "Red": palette.danger,
            "Blue": (105, 172, 225),
            "Black": (190, 176, 215),
            "Green": palette.success,
        }
        for card in deck.cards:
            stack.row(
                f"{card.copies}×  {card.name}", card.color,
                metrics.font_small, max(10, metrics.font_small - 3),
                palette.text, color_map.get(card.color, palette.muted),
                split=0.70,
            )
        stack.space()

    def _draw_matchup_decks_panel(self, spec, detail, run_identity):
        panel = self._draw_dashboard_panel(spec, accent=self._matchup_side_colors()[0])
        metrics = self.game.layout
        palette = self.game.palette
        stack = Stack(self.game, panel.x + metrics.margin, panel.y + metrics.margin, panel.width - metrics.margin * 2)
        stack.line("THE TWO FIXED DECKS", max(15, metrics.font_normal - 3), palette.text, heading=True)
        stack.line(run_identity, max(10, metrics.font_small - 3), palette.muted)
        stack.space()
        color_a, color_b, _ = self._matchup_side_colors()
        self._draw_matchup_deck(stack, detail.deck_a, "A", color_a)
        stack.rule(palette.border)
        stack.space()
        self._draw_matchup_deck(stack, detail.deck_b, "B", color_b)

    def _deck_row_height(self):
        """Height of one card line in the deck lists."""
        return self.game.text_height(self.game.layout.font_small)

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
        return max(10, self.game.layout.font_small - 2)

    def _checkpoint_bar_height(self):
        return max(10, self.game.layout.target_height // 4)

    def _draw_matchup_checkpoint_row(self, panel, row, y, final=False):
        metrics = self.game.layout
        palette = self.game.palette
        color_a, color_b, draw_color = self._matchup_side_colors()
        rect = pg.Rect(
            panel.x + metrics.margin, y,
            panel.width - metrics.margin * 2, self._checkpoint_row_height(),
        )
        pg.draw.rect(self.game.display, palette.panel_alt, rect, border_radius=RADIUS)
        pg.draw.rect(
            self.game.display,
            palette.accent if final else palette.border,
            rect,
            BORDER if final else BORDER_HAIRLINE,
            border_radius=RADIUS,
        )
        stack = Stack(self.game, rect.x + metrics.gap, rect.y + metrics.gap, rect.width - metrics.gap * 2)
        stack.line(f"Gen {row.generation} · {row.games} games", metrics.font_small, palette.text)
        if not row.valid:
            stack.line(row.issue, self._checkpoint_label_size(), palette.danger)
            return rect.bottom + metrics.gap
        rates = row.rates
        stack.cells(
            (
                (f"A {row.deck_a_wins} · {rates[0] * 100:.1f}%", color_a),
                (f"Draw {row.draws} · {rates[1] * 100:.1f}%", draw_color),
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
        return rect.bottom + metrics.gap

    def _draw_matchup_checkpoints_panel(self, spec, detail):
        panel = self._draw_dashboard_panel(spec, accent=self.game.palette.accent)
        metrics = self.game.layout
        palette = self.game.palette
        stack = Stack(self.game, panel.x + metrics.margin, panel.y + metrics.margin, panel.width - metrics.margin * 2)
        stack.line("SEAT-BALANCED CHECKPOINT OUTCOMES", max(15, metrics.font_normal - 3), palette.text, heading=True)
        stack.space(metrics.gap * 2)
        if not detail.summary_available:
            stack.line("Evaluation pending · no checkpoint summary yet", metrics.font_small, palette.accent)
            return
        if not detail.checkpoints:
            stack.line("No readable checkpoint evidence", metrics.font_small, palette.danger)
            return
        y = stack.y
        for row in detail.checkpoints:
            y = self._draw_matchup_checkpoint_row(
                panel,
                row,
                y,
                final=(row is detail.final_checkpoint),
            )
        if detail.next_checkpoint_generation is not None:
            stack.y = y
            stack.line(
                f"Next planned checkpoint: generation {detail.next_checkpoint_generation} · pending",
                self._checkpoint_label_size(),
                palette.accent,
            )

    def _draw_matchup_reading_panel(self, spec, detail, telemetry):
        panel = self._draw_dashboard_panel(spec, accent=self.game.palette.success)
        metrics = self.game.layout
        palette = self.game.palette
        stack = Stack(self.game, panel.x + metrics.margin, panel.y + metrics.margin, panel.width - metrics.margin * 2)
        color_a, color_b, draw_color = self._matchup_side_colors()
        stack.line("FINAL READING", metrics.font_normal, palette.text, heading=True)
        stack.space()
        final = detail.final_checkpoint
        if final is None:
            stack.line("Final checkpoint pending", metrics.font_normal, palette.accent)
            stack.wrapped(
                "Only a valid checkpoint at the requested final generation is treated as final.",
                max(10, metrics.font_small - 2),
                palette.muted,
            )
        else:
            rates = final.rates
            stack.line(f"Generation {final.generation} · {final.games} games", max(10, metrics.font_small - 2), palette.muted)
            for label, color in (
                (f"Deck A · {rates[0] * 100:.1f}% ({final.deck_a_wins}/{final.games})", color_a),
                (f"Deck B · {rates[2] * 100:.1f}% ({final.deck_b_wins}/{final.games})", color_b),
                (f"Draws · {rates[1] * 100:.1f}% ({final.draws}/{final.games})", draw_color),
            ):
                stack.line(label, metrics.font_small, color)
            if final.games < COMPARISON_TARGET:
                stack.line(self.tr("results_small_sample"), max(9, metrics.font_small - 3), palette.danger)
            baseline = next(
                (row for row in detail.checkpoints if row.generation == 1 and row.valid),
                None,
            )
            if baseline is not None and baseline is not final:
                change = (rates[0] - baseline.rates[0]) * 100
                stack.line(f"Deck A: {change:+.1f} points from gen 1", max(10, metrics.font_small - 2), color_a)
        stack.space()
        stack.rule(palette.border)
        stack.space()
        workload = detail.workload
        stack.line("RUN DEPTH", metrics.font_normal, palette.text, heading=True)
        stack.space()
        planned_checks = len(workload.planned_checkpoint_generations)
        facts = (
            ("Controller populations", "2 evolving"),
            ("Genomes / pop / gen", str(workload.population_size or "Unavailable")),
            ("Learning games / genome / gen", str(workload.games_per_genome_per_generation or "Unavailable")),
            ("Distinct learning games / gen", f"~{workload.learning_games_per_generation:,}"),
            ("Learning gens complete", f"{workload.completed_generations} / {workload.requested_generations}"),
            ("Checkpoint plan (games)", f"{planned_checks} × {workload.games_per_checkpoint}"),
            ("Checkpoint evidence", f"{workload.recorded_checkpoints} · {workload.recorded_evaluation_games:,} games"),
            ("Learning workload", f"~{workload.planned_learning_games:,} planned"),
            ("Evaluation workload", f"{workload.planned_evaluation_games:,} planned"),
            ("Overall workload", f"~{workload.planned_total_games:,} planned"),
            ("Completed estimate", f"~{workload.completed_total_estimate:,} games"),
        )
        for label, value in facts:
            stack.row(
                label, value,
                max(9, metrics.font_small - 7), max(10, metrics.font_small - 5),
                palette.muted, palette.text,
                split=0.58, min_height=max(22, metrics.font_small + 3),
            )

    def _draw_matchup_dashboard(self, telemetry, detail):
        self.draw_background()
        item = self.dashboard_item
        run_identity = getattr(item, "job_id", "Training run")
        status = str(getattr(item, "status", telemetry.status) or "pending").upper()
        progress = (
            f" · GEN {telemetry.generation}/{telemetry.total_generations}"
            if telemetry.total_generations > 0 and status == "RUNNING"
            else ""
        )
        self.draw_title(
            self.tr("matchup_results_title"),
            f"{status.capitalize()}{progress}",
        )
        deck_rows = (
            len(detail.deck_a.cards) + len(detail.deck_b.cards) if detail else 2
        )
        checkpoint_rows = len(detail.checkpoints) if detail else 1
        layout = matchup_dashboard_layout(
            self.game.layout,
            deck_rows=deck_rows,
            deck_row_height=self._deck_row_height(),
            checkpoint_rows=checkpoint_rows,
            checkpoint_row_height=self._checkpoint_row_height(),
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
            self._draw_empty_insights(layout.viewport, "Loading matchup evidence…")
        else:
            self._draw_matchup_decks_panel(layout.decks, detail, run_identity)
            self._draw_matchup_checkpoints_panel(layout.checkpoints, detail)
            self._draw_matchup_reading_panel(layout.reading, detail, telemetry)
        self.game.display.set_clip(None)
        self._draw_dashboard_scrollbar(layout.viewport)
        self._draw_mission_footer(layout.footer)
