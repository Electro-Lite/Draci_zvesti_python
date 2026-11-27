"""The generic performance, evaluation, matchup and conclusion pages."""

from __future__ import annotations

import math

import pygame as pg

from py_game.training_service import TrainingKind, TrainingInsights
from py_game.ui.training_setup import wilson_interval
from py_game.menu.training_screens.shared import COUNTER_KIND_VALUES
from py_game.theme import BORDER, BORDER_HAIRLINE, RADIUS, RADIUS_SM


class DashboardPages:
    """Methods for the generic performance, evaluation, matchup and conclusion pages."""

    def _draw_performance_page(self, layout, insights: TrainingInsights | None):
        content = layout["content"]
        if insights is None:
            self._draw_empty_insights(content)
            return
        metrics = self.game.layout
        is_counter = insights.run_kind in COUNTER_KIND_VALUES
        is_matchup = insights.run_kind == TrainingKind.MATCHUP_EVALUATION.value
        is_evaluation = is_counter or is_matchup
        chart_spec, facts_spec = metrics.columns(content, (0.68, 0.32))
        chart_panel = self._draw_dashboard_panel(chart_spec, accent=self.game.palette.accent)
        facts_panel = self._draw_dashboard_panel(facts_spec)
        self.game.draw_text_left(
            "COUNTER PRESSURE CURVE"
            if is_counter
            else "MATCHUP WIN-RATE CURVE"
            if is_matchup
            else "POPULATION FITNESS BAND",
            metrics.font_normal,
            chart_panel.x + metrics.margin,
            chart_panel.y + metrics.margin,
            self.game.palette.text,
            chart_panel.width - metrics.margin * 2,
            heading=True,
        )
        chart = pg.Rect(
            chart_panel.x + metrics.margin + max(32, metrics.font_small * 2),
            chart_panel.y + metrics.margin + metrics.font_normal + metrics.gap * 2,
            chart_panel.width - metrics.margin * 2 - max(32, metrics.font_small * 2),
            max(1, chart_panel.height - metrics.margin * 2 - metrics.font_normal - metrics.gap * 3 - metrics.font_small),
        )
        for index in range(5):
            y = chart.y + chart.height * index // 4
            pg.draw.line(
                self.game.display,
                self.game.palette.panel_alt,
                (chart.x, y),
                (chart.right, y),
                1,
            )
        rows = list(insights.generation_scores)
        if rows:
            values = [value for row in rows for value in row[1:4]]
            low, high = min(values), max(values)
            span = max(1.0, high - low)
            for index in range(5):
                axis_value = high - span * index / 4
                self.game.draw_text_left(
                    f"{axis_value:.0f}",
                    max(9, metrics.font_small - 3),
                    chart.x - max(30, metrics.font_small * 2),
                    chart.y + chart.height * index // 4,
                    self.game.palette.muted,
                    max(26, metrics.font_small * 2 - metrics.gap),
                )

            def points(column):
                return [
                    (
                        chart.x + round(index * chart.width / max(1, len(rows) - 1)),
                        chart.bottom - round((row[column] - low) / span * chart.height),
                    )
                    for index, row in enumerate(rows)
                ]

            series = (
                ((3, self.game.palette.success, "Deck A win rate" if is_matchup else "Selected deck win rate"),)
                if is_evaluation
                else (
                    (1, self.game.palette.danger, "Worst"),
                    (2, self.game.palette.muted, "Average"),
                    (3, self.game.palette.success, "Best"),
                )
            )
            for column, color, _label in series:
                line = points(column)
                if len(line) > 1:
                    pg.draw.lines(self.game.display, color, False, line, 3)
                for point in line:
                    pg.draw.circle(self.game.display, color, point, max(2, metrics.gap // 3))
            legend_x = chart.x
            for _column, color, label in series:
                pg.draw.circle(
                    self.game.display,
                    color,
                    (legend_x + 5, chart.bottom + metrics.gap),
                    4,
                )
                self.game.draw_text_left(
                    label,
                    max(10, metrics.font_small - 2),
                    legend_x + 13,
                    chart.bottom + metrics.gap,
                    self.game.palette.muted,
                )
                legend_x += max(58, chart.width // 4)
            self.game.draw_text_left(
                f"Gen {rows[0][0]}",
                max(9, metrics.font_small - 3),
                chart.x,
                chart.bottom + metrics.font_small + metrics.gap,
                self.game.palette.muted,
                chart.width // 2,
            )
            self.game.draw_text_left(
                f"Gen {rows[-1][0]}",
                max(9, metrics.font_small - 3),
                chart.right - max(60, chart.width // 4),
                chart.bottom + metrics.font_small + metrics.gap,
                self.game.palette.muted,
                max(60, chart.width // 4),
            )
        else:
            self.game.draw_text(
                "No generation scores recorded",
                metrics.font_small,
                chart.centerx,
                chart.centery,
                self.game.palette.muted,
            )

        self.game.draw_text_left(
            "RUN SIGNALS",
            metrics.font_normal,
            facts_panel.x + metrics.margin,
            facts_panel.y + metrics.margin,
            self.game.palette.text,
            facts_panel.width - metrics.margin * 2,
            heading=True,
        )
        final = rows[-1] if rows else None
        evaluation_total = sum(insights.evaluation)
        generation_count = max((row[0] for row in rows), default=0)
        if evaluation_total:
            facts = (
                ("Generations completed", str(generation_count or "—")),
                (
                    "Final deck win rate" if is_evaluation else "Final champion",
                    f"{final[3]:.1f}%" if final and is_evaluation else f"{final[3]:.1f}" if final else "—",
                ),
                ("Final checkpoint games", str(evaluation_total)),
                ("All checkpoint trials", str(insights.total_evaluation_games or evaluation_total)),
                ("Deck A win rate" if is_matchup else "Deck win rate", f"{insights.evaluation[0] / evaluation_total * 100:.1f}%"),
            )
        else:
            facts = (
                ("Generations completed", str(generation_count or "—")),
                ("Final champion", f"{final[3]:.1f}" if final else "—"),
                ("Final spread", f"{final[3] - final[1]:.1f}" if final else "—"),
                ("Logged matchups", str(insights.total_matches or "—")),
            )
        available_top = facts_panel.y + metrics.margin + metrics.font_normal + metrics.gap
        row_height = max(28, (facts_panel.height - metrics.margin * 2 - metrics.font_normal - metrics.gap * 2) // 5)
        for index, (label, value) in enumerate(facts):
            y = available_top + index * row_height
            self.game.draw_text_left(
                label,
                max(10, metrics.font_small - 2),
                facts_panel.x + metrics.margin,
                y,
                self.game.palette.muted,
                facts_panel.width - metrics.margin * 2,
            )
            self.game.draw_text_left(
                value,
                metrics.font_normal,
                facts_panel.x + metrics.margin,
                y + metrics.font_small,
                self.game.palette.accent,
                facts_panel.width - metrics.margin * 2,
            )
        if evaluation_total:
            bar = pg.Rect(
                facts_panel.x + metrics.margin,
                facts_panel.bottom - metrics.margin - max(14, metrics.target_height // 3),
                facts_panel.width - metrics.margin * 2,
                max(14, metrics.target_height // 3),
            )
            self.game.draw_text_left(
                f"W {insights.evaluation[0]}  •  D {insights.evaluation[1]}  •  L {insights.evaluation[2]}",
                max(10, metrics.font_small - 2),
                bar.x,
                bar.y - metrics.font_small,
                self.game.palette.muted,
                bar.width,
            )
            x = bar.x
            colors = (
                self.game.palette.success,
                self.game.palette.muted,
                self.game.palette.danger,
            )
            for count, color in zip(insights.evaluation, colors):
                width = round(bar.width * count / evaluation_total)
                if width:
                    pg.draw.rect(self.game.display, color, (x, bar.y, width, bar.height))
                x += width
            pg.draw.rect(self.game.display, self.game.palette.border, bar, BORDER_HAIRLINE, border_radius=RADIUS_SM)

    def _draw_evaluation_page(self, layout, insights: TrainingInsights | None):
        content = layout["content"]
        if insights is None:
            self._draw_empty_insights(content)
            return
        metrics = self.game.layout
        is_counter = insights.run_kind in COUNTER_KIND_VALUES
        is_matchup = insights.run_kind == TrainingKind.MATCHUP_EVALUATION.value
        hero_spec, outcomes_spec = metrics.columns(content, (0.40, 0.60))
        hero = self._draw_dashboard_panel(hero_spec, accent=self.game.palette.accent)
        outcomes = self._draw_dashboard_panel(outcomes_spec)
        wins, draws, losses = insights.evaluation
        total = wins + draws + losses
        win_rate = wins / total if total else 0.0

        self.game.draw_text_left(
            "FINAL COUNTER POPULATION" if is_counter else "FINAL MATCHUP CHECKPOINT",
            metrics.font_normal,
            hero.x + metrics.margin,
            hero.y + metrics.margin,
            self.game.palette.accent,
            hero.width - metrics.margin * 2,
            heading=True,
        )
        self.game.draw_text_left(
            (
                f"{insights.subject} vs {insights.opponent}"
                if insights.opponent
                else insights.subject or "Selected deck"
            ),
            metrics.font_small,
            hero.x + metrics.margin,
            hero.y + metrics.margin + metrics.font_normal,
            self.game.palette.muted,
            hero.width - metrics.margin * 2,
        )
        radius = max(38, min(hero.width, hero.height) // 5)
        center = (hero.centerx, hero.centery)
        ring = pg.Rect(center[0] - radius, center[1] - radius, radius * 2, radius * 2)
        pg.draw.arc(self.game.display, self.game.palette.disabled, ring, 0, math.tau, 12)
        if total:
            pg.draw.arc(
                self.game.display,
                self.game.palette.success,
                ring,
                -math.pi / 2,
                -math.pi / 2 + math.tau * win_rate,
                12,
            )
        self.game.draw_text(
            f"{win_rate * 100:.0f}%" if total else "—",
            metrics.font_large,
            center[0],
            center[1] - metrics.font_small // 2,
            self.game.palette.success if total else self.game.palette.muted,
        )
        self.game.draw_text(
            "WIN RATE" if total else "EVALUATION PENDING",
            max(10, metrics.font_small - 2),
            center[0],
            center[1] + metrics.font_large // 2,
            self.game.palette.muted,
        )
        if total:
            interval_low, interval_high = wilson_interval(wins, total)
            self.game.draw_text(
                f"95% range {interval_low * 100:.0f}–{interval_high * 100:.0f}%",
                max(10, metrics.font_small - 2),
                center[0],
                center[1] + metrics.font_large // 2 + metrics.font_small,
                self.game.palette.accent,
            )
        elapsed = (
            f" • {insights.elapsed_seconds / 60:.1f} total run min"
            if insights.elapsed_seconds is not None
            else ""
        )
        self.game.draw_text(
            f"{total} test games{elapsed}" if total else "Runs after evolution completes",
            metrics.font_small,
            hero.centerx,
            hero.bottom - metrics.margin,
            self.game.palette.text,
        )

        self.game.draw_text_left(
            (
                "COUNTER GENERATIONS"
                if is_counter
                else "CONTROLLER CHECKPOINTS"
                if insights.skill_evaluations
                else "OUTCOME MIX"
            ),
            metrics.font_normal,
            outcomes.x + metrics.margin,
            outcomes.y + metrics.margin,
            self.game.palette.text,
            outcomes.width - metrics.margin * 2,
        )
        top = outcomes.y + metrics.margin + metrics.font_normal + metrics.gap * 2
        available = outcomes.bottom - metrics.margin * 2 - metrics.font_small - top
        if insights.skill_evaluations:
            rows = insights.skill_evaluations[-4:]
            row_height = max(42, available // max(1, len(rows)))
            gate_names = {10: "EARLY", 25: "DEVELOPING", 40: "MATURE"}
            colors = (
                self.game.palette.success,
                self.game.palette.muted,
                self.game.palette.danger,
            )
            for index, (generation, row_wins, row_draws, row_losses) in enumerate(rows):
                y = top + index * row_height
                row_total = row_wins + row_draws + row_losses
                rate = row_wins / row_total if row_total else 0.0
                gate = (
                    f"COUNTER {generation}"
                    if is_counter
                    else gate_names.get(generation, "FINAL")
                )
                checkpoint_label = (
                    f"{gate}" if is_counter else f"{gate} · GEN {generation}"
                    if outcomes.width < 600
                    else f"{gate} · GENERATION {generation}"
                )
                self.game.draw_text_left(
                    checkpoint_label,
                    metrics.font_small,
                    outcomes.x + metrics.margin,
                    y,
                    self.game.palette.text,
                    max(1, outcomes.width * 48 // 100 - metrics.margin),
                )
                self.game.draw_text_left(
                    f"{rate * 100:.1f}% · W {row_wins} D {row_draws} L {row_losses}",
                    max(10, metrics.font_small - 2),
                    outcomes.x + outcomes.width * 52 // 100,
                    y,
                    self.game.palette.accent,
                    max(1, outcomes.width * 48 // 100 - metrics.margin),
                )
                bar = pg.Rect(
                    outcomes.x + metrics.margin,
                    y + metrics.font_small + metrics.gap,
                    outcomes.width - metrics.margin * 2,
                    max(12, metrics.target_height // 3),
                )
                pg.draw.rect(self.game.display, self.game.palette.disabled, bar, border_radius=RADIUS_SM)
                cursor = bar.x
                for count, color in zip((row_wins, row_draws, row_losses), colors):
                    width = round(bar.width * count / row_total) if row_total else 0
                    if width:
                        pg.draw.rect(self.game.display, color, (cursor, bar.y, width, bar.height))
                    cursor += width
                pg.draw.rect(self.game.display, self.game.palette.border, bar, BORDER_HAIRLINE, border_radius=RADIUS_SM)
        else:
            labels = (
                ("Selected deck victories" if is_counter else "Deck A victories", wins, self.game.palette.success),
                ("Draws", draws, self.game.palette.muted),
                ("Counter victories" if is_counter else "Deck B victories", losses, self.game.palette.danger),
            )
            row_height = max(36, available // 3)
            for index, (label, count, color) in enumerate(labels):
                y = top + index * row_height
                percentage = count / total if total else 0.0
                self.game.draw_text_left(label, metrics.font_small, outcomes.x + metrics.margin, y, self.game.palette.text, outcomes.width - metrics.margin * 2)
                self.game.draw_text_left(
                    f"{count}  ·  {percentage * 100:.1f}%" if total else "pending",
                    max(10, metrics.font_small - 2),
                    outcomes.right - metrics.margin - max(100, outcomes.width // 4),
                    y,
                    color,
                    max(100, outcomes.width // 4),
                )
                self._draw_dashboard_bar(
                    pg.Rect(outcomes.x + metrics.margin, y + metrics.font_small + metrics.gap, outcomes.width - metrics.margin * 2, max(12, metrics.target_height // 3)),
                    percentage,
                    color,
                )
        footer_text = (
            f"{insights.total_evaluation_games or total} trials · {insights.opponent}"
        )
        if is_counter and insights.top_counter_name:
            rate = (
                f" ({insights.top_counter_win_rate * 100:.1f}% counter win rate)"
                if insights.top_counter_win_rate is not None
                else ""
            )
            footer_text = f"Top counter: {insights.top_counter_name}{rate}"
        self.game.draw_text_left(
            footer_text,
            max(10, metrics.font_small - 2),
            outcomes.x + metrics.margin,
            outcomes.bottom - metrics.margin,
            self.game.palette.muted,
            outcomes.width - metrics.margin * 2,
        )

    def _draw_matchup_card(self, rect, item, color, all_scores):
        metrics = self.game.layout
        pg.draw.rect(self.game.display, self.game.palette.panel_alt, rect, border_radius=RADIUS)
        pg.draw.rect(self.game.display, color, rect, BORDER, border_radius=RADIUS)
        self.game.draw_text_left(
            f"{item.deck_1}  VS  {item.deck_2}",
            metrics.font_small,
            rect.x + metrics.gap,
            rect.y + metrics.gap + metrics.font_small // 2,
            self.game.palette.text,
            rect.width - metrics.gap * 2,
        )
        self.game.draw_text_left(
            f"Deck 1 fitness {item.score:+.1f}  •  generation {item.generation}  •  {item.shared_cards} shared cards",
            max(10, metrics.font_small - 2),
            rect.x + metrics.gap,
            rect.y + metrics.gap + metrics.font_small * 2,
            color,
            rect.width - metrics.gap * 2,
        )
        snippets = (
            ", ".join(item.deck_1_cards[:4]),
            ", ".join(item.deck_2_cards[:4]),
        )
        self.game.draw_text_left(
            snippets[0],
            max(10, metrics.font_small - 3),
            rect.x + metrics.gap,
            rect.bottom - metrics.gap - metrics.font_small,
            self.game.palette.muted,
            rect.width - metrics.gap * 2,
        )
        self.game.draw_text_left(
            snippets[1],
            max(10, metrics.font_small - 3),
            rect.x + metrics.gap,
            rect.bottom - metrics.gap,
            self.game.palette.muted,
            rect.width - metrics.gap * 2,
        )
        bar = pg.Rect(
            rect.x + metrics.gap,
            rect.centery + metrics.gap // 2,
            rect.width - metrics.gap * 2,
            max(8, metrics.gap),
        )
        pg.draw.rect(self.game.display, self.game.palette.disabled, bar, border_radius=RADIUS_SM)
        center_x = bar.centerx
        max_abs = max((abs(score) for score in all_scores), default=1.0) or 1.0
        extent = round((bar.width // 2) * abs(item.score) / max_abs)
        fill = pg.Rect(
            center_x if item.score >= 0 else center_x - extent,
            bar.y,
            max(1, extent),
            bar.height,
        )
        pg.draw.rect(self.game.display, color, fill, border_radius=RADIUS_SM)
        pg.draw.line(
            self.game.display,
            self.game.palette.text,
            (center_x, bar.y - 2),
            (center_x, bar.bottom + 2),
            1,
        )
        pg.draw.rect(self.game.display, self.game.palette.border, bar, BORDER_HAIRLINE, border_radius=RADIUS_SM)

    def _draw_matchups_page(self, layout, insights: TrainingInsights | None):
        content = layout["content"]
        if insights is None:
            self._draw_empty_insights(content)
            return
        metrics = self.game.layout
        favorable_spec, difficult_spec = metrics.columns(content, (1, 1))
        groups = (
            (favorable_spec, "STRONGEST DECK 1 RESULTS", insights.favorable_matchups, self.game.palette.success),
            (difficult_spec, "WEAKEST DECK 1 RESULTS", insights.difficult_matchups, self.game.palette.danger),
        )
        all_items = tuple(insights.favorable_matchups) + tuple(insights.difficult_matchups)
        all_scores = [item.score for item in all_items] or [0.0, 1.0]
        for spec, title, items, color in groups:
            panel = self._draw_dashboard_panel(spec, accent=color)
            self.game.draw_text_left(
                title,
                metrics.font_normal,
                panel.x + metrics.margin,
                panel.y + metrics.margin,
                color,
                panel.width - metrics.margin * 2,
                heading=True,
            )
            self.game.draw_text_left(
                "Deck 1 perspective · at most 7 shared card copies",
                max(10, metrics.font_small - 2),
                panel.x + metrics.margin,
                panel.y + metrics.margin + metrics.font_normal,
                self.game.palette.muted,
                panel.width - metrics.margin * 2,
            )
            if not items:
                self.game.draw_text(
                    "No diverse matchup data",
                    metrics.font_small,
                    panel.centerx,
                    panel.centery,
                    self.game.palette.muted,
                )
                continue
            top = panel.y + metrics.margin + metrics.font_normal + metrics.font_small + metrics.gap
            available = panel.bottom - metrics.margin - top
            card_gap = metrics.gap
            card_height = max(1, (available - card_gap * (len(items) - 1)) // len(items))
            for index, item in enumerate(items):
                rect = pg.Rect(
                    panel.x + metrics.margin,
                    top + index * (card_height + card_gap),
                    panel.width - metrics.margin * 2,
                    card_height,
                )
                self._draw_matchup_card(rect, item, color, all_scores)

    def _draw_conclusions_page(self, layout, insights: TrainingInsights | None):
        content = layout["content"]
        if insights is None:
            self._draw_empty_insights(content)
            return
        metrics = self.game.layout
        notes_spec, cards_spec = metrics.columns(content, (0.58, 0.42))
        notes = self._draw_dashboard_panel(notes_spec, accent=self.game.palette.accent)
        cards = self._draw_dashboard_panel(cards_spec)
        self.game.draw_text_left(
            "WHAT THIS RUN SUGGESTS",
            metrics.font_normal,
            notes.x + metrics.margin,
            notes.y + metrics.margin,
            self.game.palette.accent,
            notes.width - metrics.margin * 2,
            heading=True,
        )
        conclusions = insights.conclusions or ("More completed data is needed for conclusions.",)
        top = notes.y + metrics.margin + metrics.font_normal + metrics.gap
        available = notes.bottom - metrics.margin - top
        row_height = max(1, available // min(4, len(conclusions)))
        for index, conclusion in enumerate(conclusions[:4]):
            y = top + index * row_height
            badge = pg.Rect(notes.x + metrics.margin, y, max(22, metrics.target_height // 2), max(22, metrics.target_height // 2))
            pg.draw.rect(self.game.display, self.game.palette.panel_alt, badge, border_radius=RADIUS)
            pg.draw.rect(self.game.display, self.game.palette.accent, badge, BORDER, border_radius=RADIUS)
            self.game.draw_text(str(index + 1), metrics.font_small, badge.centerx, badge.centery, self.game.palette.accent)
            self._draw_wrapped_text(
                conclusion,
                metrics.font_small,
                badge.right + metrics.gap,
                y + metrics.font_small // 2,
                notes.right - metrics.margin - badge.right - metrics.gap,
                max_lines=max(1, min(3, row_height // max(1, metrics.font_small))),
                color=self.game.palette.text,
            )

        is_counter = insights.run_kind in COUNTER_KIND_VALUES
        is_evaluation = insights.run_kind in {
            TrainingKind.PLAYER_DECK.value,
            TrainingKind.COUNTER_V2.value,
            TrainingKind.MATCHUP_EVALUATION.value,
        }
        self.game.draw_text_left(
            "EVALUATION VERDICT" if is_evaluation else "CARD SIGNALS",
            metrics.font_normal,
            cards.x + metrics.margin,
            cards.y + metrics.margin,
            self.game.palette.text,
            cards.width - metrics.margin * 2,
            heading=True,
        )
        self.game.draw_text_left(
            (
                f"{insights.subject or 'Selected deck'} vs {insights.opponent or 'opposition'}"
                if is_evaluation
                else "Average fitness of decks containing each card"
            ),
            max(10, metrics.font_small - 2),
            cards.x + metrics.margin,
            cards.y + metrics.margin + metrics.font_normal,
            self.game.palette.muted,
            cards.width - metrics.margin * 2,
        )
        if is_evaluation:
            wins, draws, losses = insights.evaluation
            total = wins + draws + losses
            rate = wins / total if total else 0.0
            interval_low, interval_high = wilson_interval(wins, total)
            verdict = (
                "LIKELY FAVORED"
                if interval_low > 0.5
                else "LIKELY UNFAVORED"
                if interval_high < 0.5
                else "INCONCLUSIVE"
            ) if total else "PENDING"
            verdict_color = (
                self.game.palette.success
                if interval_low > 0.5
                else self.game.palette.accent
                if interval_high >= 0.5
                else self.game.palette.danger
            )
            self.game.draw_text(verdict, metrics.font_large, cards.centerx, cards.y + cards.height // 3, verdict_color)
            self.game.draw_text(
                f"{rate * 100:.1f}% win rate" if total else "No completed evaluation games",
                metrics.font_normal,
                cards.centerx,
                cards.y + cards.height // 3 + metrics.font_large,
                self.game.palette.text,
            )
            self.game.draw_text(
                f"W {wins}  •  D {draws}  •  L {losses}  •  {total} games",
                metrics.font_small,
                cards.centerx,
                cards.y + cards.height * 2 // 3,
                self.game.palette.muted,
            )
            self.game.draw_text(
                f"95% win-rate range {interval_low * 100:.0f}–{interval_high * 100:.0f}% · descriptive, not causal",
                max(10, metrics.font_small - 2),
                cards.centerx,
                cards.y + cards.height * 2 // 3 + metrics.font_normal,
                self.game.palette.accent,
            )
            if is_counter and insights.top_counter_name:
                counter_rate = (
                    f" · {insights.top_counter_win_rate * 100:.1f}% wins"
                    if insights.top_counter_win_rate is not None
                    else ""
                )
                self.game.draw_text(
                    f"Top counter: {insights.top_counter_name}{counter_rate}",
                    max(10, metrics.font_small - 2),
                    cards.centerx,
                    cards.bottom - metrics.margin,
                    self.game.palette.danger,
                )
            return
        if not insights.top_cards:
            self.game.draw_text(
                "No cross-deck card data for this run",
                metrics.font_small,
                cards.centerx,
                cards.centery,
                self.game.palette.muted,
            )
            return
        max_score = max(abs(score) for _card, score, _uses in insights.top_cards) or 1.0
        top = cards.y + metrics.margin + metrics.font_normal + metrics.font_small + metrics.gap * 2
        row_height = max(24, (cards.bottom - metrics.margin - top) // len(insights.top_cards))
        for index, (card, score, uses) in enumerate(insights.top_cards):
            y = top + index * row_height
            self.game.draw_text_left(
                card,
                metrics.font_small,
                cards.x + metrics.margin,
                y,
                self.game.palette.text,
                cards.width - metrics.margin * 2,
            )
            label_width = max(80, cards.width // 5)
            bar = pg.Rect(
                cards.x + metrics.margin,
                y + metrics.font_small,
                max(1, cards.width - metrics.margin * 2 - label_width),
                max(8, metrics.gap),
            )
            self._draw_dashboard_bar(bar, abs(score) / max_score, self.game.palette.success)
            self.game.draw_text_left(
                f"{score:.1f} · {uses}x",
                max(10, metrics.font_small - 3),
                bar.right + metrics.gap,
                bar.centery,
                self.game.palette.muted,
                label_width - metrics.gap,
            )
