"""The fixed-deck matchup results screen."""

from __future__ import annotations

import pygame as pg

from py_game.counter_presentation import COMPARISON_TARGET
from py_game.ui.matchup_dashboard import matchup_dashboard_layout
from py_game.theme import BORDER, BORDER_HAIRLINE, RADIUS, RADIUS_SM


class MatchupScreen:
    """Methods for the fixed-deck matchup results screen."""

    def _draw_matchup_deck(self, panel, deck, side, y, color):
        metrics = self.game.layout
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        self.game.draw_text_left(
            f"DECK {side}", metrics.font_small, x, y, color, width
        )
        y += metrics.font_normal
        self.game.draw_text_left(
            deck.name or deck.deck_id or f"Deck {side}",
            metrics.font_normal,
            x,
            y,
            self.game.palette.text,
            width,
        )
        y += metrics.font_normal
        self.game.draw_text_left(
            f"ID {deck.deck_id or 'unavailable'}",
            max(10, metrics.font_small - 3),
            x,
            y,
            self.game.palette.muted,
            width,
        )
        y += metrics.font_small + metrics.gap
        if not deck.composition_available:
            self.game.draw_text_left(
                "Composition unavailable",
                metrics.font_small,
                x,
                y,
                self.game.palette.danger,
                width,
            )
            return y + metrics.font_small + metrics.gap * 2
        if not deck.cards:
            self.game.draw_text_left(
                "No cards in the current saved deck",
                metrics.font_small,
                x,
                y,
                self.game.palette.muted,
                width,
            )
            return y + metrics.font_small + metrics.gap * 2
        color_map = {
            "Red": self.game.palette.danger,
            "Blue": (105, 172, 225),
            "Black": (190, 176, 215),
            "Green": self.game.palette.success,
        }
        line_height = max(18, metrics.font_small + 3)
        for card in deck.cards:
            self.game.draw_text_left(
                f"{card.copies}×  {card.name}",
                metrics.font_small,
                x,
                y,
                self.game.palette.text,
                max(1, width * 68 // 100),
            )
            self.game.draw_text_left(
                card.color,
                max(10, metrics.font_small - 3),
                x + width * 70 // 100,
                y,
                color_map.get(card.color, self.game.palette.muted),
                max(1, width * 30 // 100),
            )
            y += line_height
        return y + metrics.gap

    def _draw_matchup_decks_panel(self, spec, detail, run_identity):
        panel = self._draw_dashboard_panel(spec, accent=self._matchup_side_colors()[0])
        metrics = self.game.layout
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        y = panel.y + metrics.margin
        self.game.draw_text_left(
            "THE TWO FIXED DECKS",
            max(15, metrics.font_normal - 3),
            x,
            y,
            self.game.palette.text,
            width,
            heading=True,
        )
        y += metrics.font_normal
        self.game.draw_text_left(
            run_identity,
            max(10, metrics.font_small - 3),
            x,
            y,
            self.game.palette.muted,
            width,
        )
        y += metrics.font_small + metrics.gap * 2
        color_a, color_b, _ = self._matchup_side_colors()
        y = self._draw_matchup_deck(panel, detail.deck_a, "A", y, color_a)
        pg.draw.line(
            self.game.display,
            self.game.palette.border,
            (x, y),
            (panel.right - metrics.margin, y),
        )
        y += metrics.gap * 2
        y = self._draw_matchup_deck(panel, detail.deck_b, "B", y, color_b)
        self._draw_wrapped_text(
            "Compositions are current database records, not training-time snapshots.",
            max(9, metrics.font_small - 4),
            x,
            y + metrics.gap,
            width,
            max_lines=2,
            color=self.game.palette.muted,
        )

    def _draw_matchup_checkpoint_row(self, panel, row, y, final=False):
        metrics = self.game.layout
        color_a, color_b, draw_color = self._matchup_side_colors()
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        height = max(68, metrics.target_height + metrics.gap * 2)
        rect = pg.Rect(x, y, width, height)
        pg.draw.rect(self.game.display, self.game.palette.panel_alt, rect, border_radius=RADIUS)
        pg.draw.rect(
            self.game.display,
            self.game.palette.accent if final else self.game.palette.border,
            rect,
            BORDER if final else BORDER_HAIRLINE,
            border_radius=RADIUS,
        )
        self.game.draw_text_left(
            f"Gen {row.generation} · {row.games} games",
            metrics.font_small,
            rect.x + metrics.gap,
            rect.y + metrics.font_small,
            self.game.palette.text,
            rect.width - metrics.gap * 2,
        )
        if not row.valid:
            self.game.draw_text_left(
                row.issue,
                max(10, metrics.font_small - 2),
                rect.x + metrics.gap,
                rect.centery + metrics.gap,
                self.game.palette.danger,
                rect.width - metrics.gap * 2,
            )
            return rect.bottom + metrics.gap
        rates = row.rates
        labels = (
            (f"A {row.deck_a_wins} · {rates[0] * 100:.1f}%", color_a),
            (f"Draw {row.draws} · {rates[1] * 100:.1f}%", draw_color),
            (f"B {row.deck_b_wins} · {rates[2] * 100:.1f}%", color_b),
        )
        label_y = rect.y + metrics.font_small * 2 + metrics.gap
        for index, (label, color) in enumerate(labels):
            self.game.draw_text_left(
                label,
                max(10, metrics.font_small - 2),
                rect.x + metrics.gap + index * (rect.width - metrics.gap * 2) // 3,
                label_y,
                color,
                (rect.width - metrics.gap * 2) // 3,
            )
        bar = pg.Rect(
            rect.x + metrics.gap,
            rect.bottom - metrics.gap - max(10, metrics.target_height // 4),
            rect.width - metrics.gap * 2,
            max(10, metrics.target_height // 4),
        )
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
        pg.draw.rect(self.game.display, self.game.palette.border, bar, BORDER_HAIRLINE, border_radius=RADIUS_SM)
        return rect.bottom + metrics.gap

    def _draw_matchup_checkpoints_panel(self, spec, detail):
        panel = self._draw_dashboard_panel(spec, accent=self.game.palette.accent)
        metrics = self.game.layout
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        y = panel.y + metrics.margin
        self.game.draw_text_left(
            "SEAT-BALANCED CHECKPOINT OUTCOMES",
            max(15, metrics.font_normal - 3),
            x,
            y,
            self.game.palette.text,
            width,
            heading=True,
        )
        y += metrics.font_normal
        self.game.draw_text_left(
            "Every percentage uses all games in that checkpoint.",
            max(10, metrics.font_small - 2),
            x,
            y,
            self.game.palette.muted,
            width,
        )
        y += metrics.font_small + metrics.gap * 2
        if not detail.summary_available:
            self.game.draw_text_left(
                "Evaluation pending · no checkpoint summary yet",
                metrics.font_small,
                x,
                y,
                self.game.palette.accent,
                width,
            )
            return
        if not detail.checkpoints:
            self.game.draw_text_left(
                "No readable checkpoint evidence",
                metrics.font_small,
                x,
                y,
                self.game.palette.danger,
                width,
            )
            return
        for row in detail.checkpoints:
            y = self._draw_matchup_checkpoint_row(
                panel,
                row,
                y,
                final=(row is detail.final_checkpoint),
            )
        if detail.next_checkpoint_generation is not None:
            self.game.draw_text_left(
                f"Next planned checkpoint: generation {detail.next_checkpoint_generation} · pending",
                max(10, metrics.font_small - 2),
                x,
                y + metrics.gap,
                self.game.palette.accent,
                width,
            )

    def _draw_matchup_reading_panel(self, spec, detail, telemetry):
        panel = self._draw_dashboard_panel(spec, accent=self.game.palette.success)
        metrics = self.game.layout
        x = panel.x + metrics.margin
        width = panel.width - metrics.margin * 2
        y = panel.y + metrics.margin
        color_a, color_b, draw_color = self._matchup_side_colors()
        self.game.draw_text_left(
            "FINAL READING", metrics.font_normal, x, y, self.game.palette.text, width,
            heading=True,
        )
        y += metrics.font_normal + metrics.gap
        final = detail.final_checkpoint
        if final is None:
            self.game.draw_text_left(
                "Final checkpoint pending",
                metrics.font_normal,
                x,
                y,
                self.game.palette.accent,
                width,
            )
            y += metrics.font_normal
            self._draw_wrapped_text(
                "Only a valid checkpoint at the requested final generation is treated as final.",
                max(10, metrics.font_small - 2),
                x,
                y,
                width,
                max_lines=3,
                color=self.game.palette.muted,
            )
            y += metrics.font_small * 3 + metrics.gap
        else:
            rates = final.rates
            self.game.draw_text_left(
                f"Generation {final.generation} · {final.games} games",
                max(10, metrics.font_small - 2),
                x,
                y,
                self.game.palette.muted,
                width,
            )
            y += metrics.font_normal
            for label, color in (
                (f"Deck A · {rates[0] * 100:.1f}% ({final.deck_a_wins}/{final.games})", color_a),
                (f"Deck B · {rates[2] * 100:.1f}% ({final.deck_b_wins}/{final.games})", color_b),
                (f"Draws · {rates[1] * 100:.1f}% ({final.draws}/{final.games})", draw_color),
            ):
                self.game.draw_text_left(label, metrics.font_small, x, y, color, width)
                y += metrics.font_normal
            if final.games < COMPARISON_TARGET:
                self._draw_wrapped_text(
                    "Exploratory sample · below 1,000-game comparison target",
                    max(9, metrics.font_small - 4),
                    x,
                    y,
                    width,
                    max_lines=2,
                    color=self.game.palette.danger,
                )
                y += metrics.font_small * 2
            baseline = next(
                (row for row in detail.checkpoints if row.generation == 1 and row.valid),
                None,
            )
            if baseline is not None and baseline is not final:
                change = (rates[0] - baseline.rates[0]) * 100
                self.game.draw_text_left(
                    f"Deck A: {change:+.1f} points from gen 1",
                    max(10, metrics.font_small - 2),
                    x,
                    y,
                    color_a,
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
        workload = detail.workload
        self.game.draw_text_left(
            "RUN DEPTH", metrics.font_normal, x, y, self.game.palette.text, width,
            heading=True,
        )
        y += metrics.font_normal + metrics.gap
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
        label_size = max(9, metrics.font_small - 7)
        value_size = max(10, metrics.font_small - 5)
        row_height = max(22, metrics.font_small + 3)
        for label, value in facts:
            self.game.draw_text_left(
                label,
                label_size,
                x,
                y,
                self.game.palette.muted,
                max(1, width * 56 // 100),
            )
            self.game.draw_text_left(
                value,
                value_size,
                x + width * 58 // 100,
                y,
                self.game.palette.text,
                max(1, width * 42 // 100),
            )
            y += row_height
        self._draw_wrapped_text(
            "Learning totals are configuration-derived estimates. Checkpoint trials are fresh, seat-balanced games and are not learning games.",
            label_size,
            x,
            y,
            width,
            max_lines=4,
            color=self.game.palette.accent,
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
            "Deck duel / checkpoint study",
            f"Training Arena · {status}{progress}",
        )
        deck_rows = (
            len(detail.deck_a.cards) + len(detail.deck_b.cards) if detail else 2
        )
        checkpoint_rows = len(detail.checkpoints) if detail else 1
        layout = matchup_dashboard_layout(
            self.game.layout,
            deck_rows=deck_rows,
            checkpoint_rows=checkpoint_rows,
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
