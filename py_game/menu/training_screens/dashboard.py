"""The shared results dashboard, progress screen and footers."""

from __future__ import annotations

import math

import pygame as pg

from py_game.training_service import (
    TrainingKind,
    TrainingInsights,
    TrainingJob,
    TrainingRunSummary,
    TrainingTelemetry,
)
from py_game.ui.layout import RectSpec
from py_game.ui.stack import Stack
from py_game.ui.training_progress import training_progress_layout
from py_game.ui.training_dashboard import training_dashboard_layout
from py_game.ui.widgets import Button
from py_game.training_lifecycle import (
    ArenaDestination,
    arena_destination,
    eta_label,
    mission_result_label,
    overall_progress,
    progress_levels,
)
from py_game.menu.training_screens.shared import COUNTER_KIND_VALUES
from py_game.theme import BORDER, BORDER_HAIRLINE, RADIUS_LG, RADIUS_SM, RADIUS_TRACK


class DashboardScreen:
    """Methods for the shared results dashboard, progress screen and footers."""

    def _check_dashboard_input(self):
        if self.adoption_source is not None or self.adoption_receipt is not None:
            self._check_adoption_input()
            return
        destination = self._arena_destination()
        if destination != ArenaDestination.RESULTS:
            self._check_progress_input(destination)
            return
        if self._dashboard_kind() in COUNTER_KIND_VALUES:
            self._check_counter_dashboard_input()
            return
        if self._dashboard_kind() == TrainingKind.MATCHUP_EVALUATION.value:
            self._check_mission_dashboard_input()
            return
        if self._dashboard_kind() in {
            TrainingKind.DECK_BUILDER.value,
            TrainingKind.DECK_POOL_V2.value,
        }:
            self._check_evolution_dashboard_input()
            return
        pages = self._dashboard_pages()
        if self.game.BACK_KEY:
            self.view = "runs"
            self.dashboard_item = None
            return
        if self.game.LEFT_KEY:
            self.dashboard_page = (self.dashboard_page - 1) % len(pages)
        elif self.game.RIGHT_KEY:
            self.dashboard_page = (self.dashboard_page + 1) % len(pages)
        if self.game.mouse_clicked:
            for button in self.dashboard_buttons:
                if button.hit_test(self.game.mouse_position):
                    if button.key == "back":
                        self.view = "runs"
                        self.dashboard_item = None
                    elif button.key == "previous":
                        self.dashboard_page = (
                            self.dashboard_page - 1
                        ) % len(pages)
                    elif button.key == "next":
                        self.dashboard_page = (
                            self.dashboard_page + 1
                        ) % len(pages)
                    elif button.key.startswith("page:"):
                        self.dashboard_page = int(button.key.split(":", 1)[1])
                    elif button.key == "stop":
                        self._stop_dashboard_job()
                    return
        if self.game.START_KEY:
            self.dashboard_page = (self.dashboard_page + 1) % len(pages)

    def _arena_destination(self):
        item = self.dashboard_item
        return arena_destination(
            str(getattr(item, "status", "pending") or "pending"),
            watched_live=getattr(self, "dashboard_watching_live", False),
            results_opened=getattr(self, "dashboard_results_opened", False),
            artifact=getattr(self, "dashboard_artifact_status", None),
        )

    def _dashboard_results_are_completed(self):
        return (
            str(getattr(self.dashboard_item, "status", "") or "").lower()
            == "completed"
        )

    def _open_dashboard_log(self):
        item = self.dashboard_item
        if not isinstance(item, TrainingJob):
            self.show_lines(
                "Historical run",
                (getattr(item, "detail", "No local process log is linked."),),
            )
            return
        lines = self.service.tail(item.log_path, 12)
        self.show_lines(item.job_id, lines or ("No trainer messages recorded yet",))

    def _check_progress_input(self, destination):
        if self.game.BACK_KEY:
            self.view = "runs"
            self.dashboard_item = None
            return
        step = max(48, self.game.layout.target_height)
        if self.game.UP_KEY:
            self.dashboard_scroll -= step
        elif self.game.DOWN_KEY:
            self.dashboard_scroll += step
        for event in self.game.events:
            if event.type == pg.KEYDOWN and event.key == pg.K_PAGEUP:
                self.dashboard_scroll -= self.game.DISPLAY_H // 2
            elif event.type == pg.KEYDOWN and event.key == pg.K_PAGEDOWN:
                self.dashboard_scroll += self.game.DISPLAY_H // 2
            elif event.type == pg.KEYDOWN and event.key == pg.K_HOME:
                self.dashboard_scroll = 0
            elif event.type == pg.KEYDOWN and event.key == pg.K_END:
                self.dashboard_scroll = self.dashboard_max_scroll
        if self.game.mouse_wheel:
            self.dashboard_scroll -= self.game.mouse_wheel * step
        self.dashboard_scroll = max(
            0, min(self.dashboard_scroll, self.dashboard_max_scroll)
        )
        if self.dashboard_buttons:
            if self.game.LEFT_KEY:
                self.dashboard_action = (self.dashboard_action - 1) % len(
                    self.dashboard_buttons
                )
            elif self.game.RIGHT_KEY:
                self.dashboard_action = (self.dashboard_action + 1) % len(
                    self.dashboard_buttons
                )
        selected = None
        if self.game.mouse_clicked:
            selected = next(
                (
                    button
                    for button in self.dashboard_buttons
                    if button.hit_test(self.game.mouse_position)
                ),
                None,
            )
        elif self.game.START_KEY and self.dashboard_buttons:
            selected = self.dashboard_buttons[
                self.dashboard_action % len(self.dashboard_buttons)
            ]
        if selected is None or not selected.enabled:
            return
        if selected.key == "back":
            self.view = "runs"
            self.dashboard_item = None
        elif selected.key == "log":
            self._open_dashboard_log()
        elif selected.key == "stop":
            self._stop_dashboard_job()
        elif selected.key == "pause":
            self._toggle_pause_dashboard_job()
        elif selected.key == "open_results":
            self.dashboard_results_opened = True
            self.dashboard_scroll = 0
            self.dashboard_action = 0

    def _check_mission_dashboard_input(self):
        """Keyboard, wheel, and footer controls shared by mission detail views."""
        if self.game.BACK_KEY:
            self.view = "runs"
            self.dashboard_item = None
            return
        scroll_step = max(48, self.game.layout.target_height)
        if self.game.UP_KEY:
            self.dashboard_scroll -= scroll_step
        elif self.game.DOWN_KEY:
            self.dashboard_scroll += scroll_step
        if self.game.mouse_wheel:
            self.dashboard_scroll -= self.game.mouse_wheel * scroll_step
        self.dashboard_scroll = max(
            0, min(self.dashboard_scroll, self.dashboard_max_scroll)
        )

        if self.dashboard_buttons:
            if self.game.LEFT_KEY:
                self.dashboard_action = (self.dashboard_action - 1) % len(
                    self.dashboard_buttons
                )
            elif self.game.RIGHT_KEY:
                self.dashboard_action = (self.dashboard_action + 1) % len(
                    self.dashboard_buttons
                )
            self.dashboard_action %= len(self.dashboard_buttons)

        selected = None
        if self.game.mouse_clicked:
            selected = next(
                (
                    button
                    for button in self.dashboard_buttons
                    if button.hit_test(self.game.mouse_position)
                ),
                None,
            )
        elif self.game.START_KEY and self.dashboard_buttons:
            selected = self.dashboard_buttons[self.dashboard_action]
        if selected is None:
            return
        if selected.key == "back":
            self.view = "runs"
            self.dashboard_item = None
        elif selected.key == "stop":
            self._stop_dashboard_job()
        elif selected.key == "help":
            self._show_help()

    def _show_help(self):
        """The one place that explains how to read results, so screens can stay short."""
        kind = self._dashboard_kind()
        if kind in COUNTER_KIND_VALUES:
            key = "help_counter"
        elif kind == TrainingKind.MATCHUP_EVALUATION.value:
            key = "help_matchup"
        else:
            key = "help_evolution"
        self.show_notes(self.tr("help_title"), self.tr(key).split("\n"))

    def _dashboard_kind(self, insights=None):
        insights = insights or self.dashboard_insights
        if insights and insights.run_kind:
            return insights.run_kind
        item = self.dashboard_item
        if isinstance(item, TrainingRunSummary):
            return item.run_kind
        return str((getattr(item, "request", None) or {}).get("kind", ""))

    def _dashboard_pages(self, insights=None):
        kind = self._dashboard_kind(insights)
        if kind == TrainingKind.MATCHUP_EVALUATION.value:
            return ("Duel",)
        if kind in COUNTER_KIND_VALUES:
            return ("Counters",)
        if kind in {
            TrainingKind.DECK_BUILDER.value,
            TrainingKind.DECK_POOL_V2.value,
        }:
            return (
                self.tr("evolution_run_pulse"),
                self.tr("evolution_population"),
                self.tr("evolution_matchups"),
                self.tr("evolution_composition"),
                self.tr("evolution_research"),
            )
        return self.BUILDER_DASHBOARD_PAGES

    def _dashboard_telemetry(self) -> TrainingTelemetry:
        now = pg.time.get_ticks()
        if (
            self.dashboard_telemetry is not None
            and now - self._dashboard_last_refresh < 800
        ):
            return self.dashboard_telemetry
        item = self.dashboard_item
        if isinstance(item, TrainingRunSummary):
            telemetry = self.service.database_telemetry(item)
        elif item is not None:
            telemetry = self.service.job_telemetry(item)
        else:
            telemetry = TrainingTelemetry(status="pending")
        self.dashboard_telemetry = telemetry
        self._dashboard_last_refresh = now
        return telemetry

    @staticmethod
    def _training_progress(telemetry: TrainingTelemetry) -> float:
        if telemetry.status == "completed":
            return 1.0
        if telemetry.phase_progress is not None:
            return max(0.0, min(1.0, telemetry.phase_progress))
        if telemetry.total_generations <= 0:
            return 0.0
        round_progress = (
            telemetry.round_completed / telemetry.round_total
            if telemetry.round_total > 0
            else 0.0
        )
        completed_generations = max(0, telemetry.generation - 1)
        return max(
            0.0,
            min(
                1.0,
                (completed_generations + round_progress)
                / telemetry.total_generations,
            ),
        )

    def _draw_dashboard_panel(self, spec, *, accent=None):
        rect = pg.Rect(spec.x, spec.y, spec.width, spec.height)
        pg.draw.rect(self.game.display, self.game.palette.panel, rect, border_radius=RADIUS_LG)
        warning = self._is_warning(accent)
        pg.draw.rect(
            self.game.display,
            accent if warning else self.game.palette.border,
            rect,
            BORDER if warning else BORDER_HAIRLINE,
            border_radius=RADIUS_LG,
        )
        return rect

    def _panel_stack(self, panel):
        """A stack for the contents of a drawn panel, inside its padding."""
        margin = self.game.layout.margin
        return Stack(self.game, panel.x + margin, panel.y + margin, panel.width - margin * 2)

    def _measured_height(self, content, width, *args, **kwargs):
        """How tall a panel of ``width`` must be to hold ``content``, padding included.

        ``content(stack, *args, **kwargs)`` is the same function that draws the
        panel; here it only measures.
        """
        margin = self.game.layout.margin
        stack = Stack(self.game, 0, 0, width - margin * 2, drawing=False)
        content(stack, *args, **kwargs)
        return stack.height + margin * 2

    def _draw_dashboard_bar(self, rect, ratio, color):
        pg.draw.rect(self.game.display, self.game.palette.disabled, rect, border_radius=RADIUS_SM)
        ratio = max(0.0, min(1.0, ratio))
        if ratio:
            fill = rect.copy()
            fill.width = max(2, round(rect.width * ratio))
            pg.draw.rect(self.game.display, color, fill, border_radius=RADIUS_SM)
        pg.draw.rect(self.game.display, self.game.palette.border, rect, BORDER_HAIRLINE, border_radius=RADIUS_SM)

    @staticmethod
    def _duration_label(seconds):
        if seconds is None:
            return "—"
        seconds = max(0, round(seconds))
        if seconds < 60:
            return f"{seconds}s"
        hours, remainder = divmod(seconds, 3600)
        minutes = remainder // 60
        return f"{hours}h {minutes}m" if hours else f"{minutes}m"

    @staticmethod
    def _phase_label(phase):
        return {
            "controller_training": "Training controller",
            "checkpoint_evaluation": "Evaluating controller maturity",
            "counter_controller_training": "Training persistent controllers",
            "counter_evolution": "Evolving counter decks",
            "matchup_evaluation": "Evaluating deck matchup",
            "deck_evolution": "Evolving candidate decks",
            "training": "Training",
            "completed": "Run complete",
            "failed": "Run failed",
            "cancelled": "Run stopped",
            "interrupted": "Run interrupted",
        }.get(phase, str(phase or "Preparing").replace("_", " ").title())

    def _draw_dashboard_navigation(self, layout, insights=None):
        tabs = layout["tabs"]
        gap = self.game.layout.gap
        pages = self._dashboard_pages(insights)
        tab_width = (tabs.width - gap * (len(pages) - 1)) // len(pages)
        for index, label in enumerate(pages):
            rect = RectSpec(
                tabs.x + index * (tab_width + gap),
                tabs.y,
                tab_width,
                tabs.height,
            )
            self.dashboard_buttons.append(
                Button(
                    f"page:{index}",
                    label,
                    rect,
                    selected=index == self.dashboard_page,
                    hovered=rect.contains(self.game.mouse_position),
                )
            )

    def _draw_dashboard_footer(self, layout):
        footer = layout["footer"]
        gap = self.game.layout.gap
        labels = [("back", "Back to runs")]
        if self._can_stop_dashboard_job():
            labels.append(("stop", "Stop training"))
        labels.extend(
            (("previous", "Previous section"), ("next", "Next section"))
        )
        width = (footer.width - gap * (len(labels) - 1)) // len(labels)
        for index, (key, label) in enumerate(labels):
            rect = RectSpec(
                footer.x + index * (width + gap),
                footer.y,
                width,
                footer.height,
            )
            self.dashboard_buttons.append(
                Button(
                    key,
                    label,
                    rect,
                    selected=key == "next",
                    hovered=rect.contains(self.game.mouse_position),
                )
            )
        self.draw_buttons(self.dashboard_buttons)

    def _draw_empty_insights(self, content, message="Analyzing this run…"):
        panel = self._draw_dashboard_panel(content, accent=self.game.palette.accent)
        self.game.draw_text(
            message,
            self.game.layout.font_normal,
            panel.centerx,
            panel.centery,
            self.game.palette.muted,
        )

    def _draw_wrapped_text(self, text, size, x, y, max_width, max_lines=3, color=None):
        font = pg.font.Font(self.game.font_name, int(size))
        words = str(text).split()
        lines = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if current and font.size(candidate)[0] > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        truncated = len(lines) > max_lines
        lines = lines[:max_lines]
        if truncated and lines:
            while font.size(lines[-1] + "…")[0] > max_width and lines[-1]:
                lines[-1] = lines[-1][:-1]
            lines[-1] += "…"
        line_height = font.get_linesize()
        for index, line in enumerate(lines):
            self.game.draw_text_left(
                line,
                size,
                x,
                y + index * line_height,
                color or self.game.palette.text,
                max_width,
            )

    def _draw_dashboard_scrollbar(self, viewport):
        if self.dashboard_max_scroll <= 0:
            return
        track = pg.Rect(viewport.right - 4, viewport.y, 4, viewport.height)
        total = viewport.height + self.dashboard_max_scroll
        thumb_height = max(28, round(viewport.height * viewport.height / total))
        travel = viewport.height - thumb_height
        top = viewport.y + round(
            travel * self.dashboard_scroll / self.dashboard_max_scroll
        )
        pg.draw.rect(self.game.display, self.game.palette.disabled, track, border_radius=RADIUS_TRACK)
        pg.draw.rect(
            self.game.display,
            self.game.palette.accent,
            (track.x, top, track.width, thumb_height),
            border_radius=RADIUS_TRACK,
        )

    def _draw_progress_footer(self, footer, destination):
        labels = [("back", self.tr("training_back_runs")), ("log", self.tr("training_view_log"))]
        item = self.dashboard_item
        status = str(getattr(item, "status", "") or "").lower()
        if (
            destination == ArenaDestination.PROGRESS
            and isinstance(item, TrainingJob)
            and (self.service.can_pause(item) or self.service.can_resume(item))
        ):
            labels.append(
                ("pause", "Resume training" if item.status == "paused" else "Pause training")
            )
        if destination == ArenaDestination.PROGRESS and self._can_stop_dashboard_job():
            labels.append(("stop", "Stop training"))
        if destination == ArenaDestination.COMPLETION_HANDOFF:
            artifact = self.dashboard_artifact_status
            labels.append(
                (
                    "open_results",
                    f"Open {mission_result_label(self._dashboard_kind())}",
                )
            )
        elif (
            (
                destination == ArenaDestination.TERMINAL
                or destination == ArenaDestination.PROGRESS and status == "paused"
            )
            and self.dashboard_artifact_status is not None
            and self.dashboard_artifact_status.ready
        ):
            labels.append(("open_results", self.tr("training_view_partial")))
        gap = self.game.layout.gap
        width = (footer.width - gap * (len(labels) - 1)) // max(1, len(labels))
        self.dashboard_buttons = []
        for index, (key, label) in enumerate(labels):
            enabled = not (
                key == "open_results"
                and not (
                    self.dashboard_artifact_status is not None
                    and self.dashboard_artifact_status.ready
                    and self.dashboard_insights is not None
                )
            )
            rect = RectSpec(
                footer.x + index * (width + gap),
                footer.y,
                width,
                footer.height,
            )
            self.dashboard_buttons.append(
                Button(
                    key,
                    label,
                    rect,
                    enabled=enabled,
                    selected=index == self.dashboard_action,
                    hovered=rect.contains(self.game.mouse_position),
                    destructive=key == "stop",
                )
            )
        if self.dashboard_buttons:
            self.dashboard_action %= len(self.dashboard_buttons)
            for index, button in enumerate(self.dashboard_buttons):
                button.selected = index == self.dashboard_action
        self.draw_buttons(self.dashboard_buttons)

    def _draw_training_progress(self, telemetry, destination):
        self.draw_background()
        item = self.dashboard_item
        kind = self._dashboard_kind()
        status = str(getattr(item, "status", telemetry.status) or "pending").lower()
        identity = (
            f"{item.run_id} · {item.title}"
            if isinstance(item, TrainingRunSummary)
            else str(
                (getattr(item, "request", {}) or {}).get("run_label")
                or getattr(item, "job_id", "Training run")
            )
        )
        if destination == ArenaDestination.PROGRESS:
            title = (
                self.tr("training_paused")
                if status == "paused"
                else self.tr("training_stopping")
                if status == "stopping"
                else self.tr("training_in_progress")
            )
            subtitle = f"{self._mission_label(kind)} · {identity}"
        elif destination == ArenaDestination.COMPLETION_HANDOFF:
            title = self.tr("training_complete")
            subtitle = f"{self._mission_label(kind)} · {identity}"
        else:
            title = self.tr("training_failed")
            subtitle = f"{self._mission_label(kind)} · {identity} · {self._status_display_label(status).upper()}"
        self.draw_title(title, subtitle)
        layout = training_progress_layout(
            self.game.layout,
            scroll=self.dashboard_scroll,
        )
        self.dashboard_max_scroll = layout.max_scroll
        self.dashboard_scroll = min(self.dashboard_scroll, layout.max_scroll)
        viewport_rect = pg.Rect(
            layout.viewport.x,
            layout.viewport.y,
            layout.viewport.width,
            layout.viewport.height,
        )
        self.game.display.set_clip(viewport_rect)
        metrics = self.game.layout
        progress = overall_progress(telemetry)
        status_color = (
            self.game.palette.success
            if destination == ArenaDestination.COMPLETION_HANDOFF
            and self.dashboard_artifact_status is not None
            and self.dashboard_artifact_status.ready
            else self.game.palette.danger
            if destination == ArenaDestination.COMPLETION_HANDOFF
            and self.dashboard_artifact_status is not None
            and self.dashboard_artifact_status.state == "invalid"
            else self.game.palette.danger
            if destination == ArenaDestination.TERMINAL
            else self.game.palette.accent
        )

        hero = self._draw_dashboard_panel(layout.hero, accent=status_color)
        radius = max(38, min(70, hero.height // 3))
        center = (hero.x + metrics.margin + radius, hero.centery)
        ring = pg.Rect(center[0] - radius, center[1] - radius, radius * 2, radius * 2)
        pg.draw.arc(self.game.display, self.game.palette.disabled, ring, 0, math.tau, 10)
        if progress is None:
            angle = (pg.time.get_ticks() % 1800) / 1800 * math.tau
            pg.draw.arc(
                self.game.display,
                status_color,
                ring,
                angle,
                angle + math.pi * 0.65,
                10,
            )
            ring_text = "…"
        else:
            pg.draw.arc(
                self.game.display,
                status_color,
                ring,
                -math.pi / 2,
                -math.pi / 2 + math.tau * progress,
                10,
            )
            ring_text = f"{round(progress * 100)}%"
        self.game.draw_text(
            ring_text, metrics.font_large, center[0], center[1], status_color
        )
        hero_x = center[0] + radius + metrics.margin
        hero_width = max(1, hero.right - metrics.margin - hero_x)
        if destination == ArenaDestination.PROGRESS:
            eyebrow = (
                f"Checkpoint: outer generation {item.paused_generation}"
                if status == "paused" and isinstance(item, TrainingJob)
                else f"Generation {telemetry.generation} / {telemetry.total_generations}"
                if telemetry.total_generations
                else "Waiting for measured work counters"
            )
            heading = f"Current phase: {self._phase_label(telemetry.phase)}"
            note = "" if status == "paused" else "Results unlock when the run finishes."
        elif destination == ArenaDestination.COMPLETION_HANDOFF:
            artifact = self.dashboard_artifact_status
            eyebrow = "Authoritative job status: completed"
            heading = (
                "The run finished and its result artifact is ready"
                if artifact is not None and artifact.ready
                else "Results are unavailable"
                if artifact is not None and artifact.state == "invalid"
                else "Preparing results…"
            )
            note = (
                artifact.message
                if artifact is not None
                else "Verifying the mission result artifact in the background"
            )
        else:
            eyebrow = self.tr("training_stopped_generation", done=telemetry.generation, total=telemetry.total_generations or "?")
            partial_artifact = self.dashboard_artifact_status
            heading = (
                self.tr("training_partial_available")
                if partial_artifact is not None and partial_artifact.ready
                else self.tr("training_no_partial")
            )
            note = (
                self._localized_telemetry_text(partial_artifact.message)
                if partial_artifact is not None
                else "Checking stored evidence from the unfinished run."
            )
        self.game.draw_text_left(
            eyebrow,
            metrics.font_small,
            hero_x,
            hero.y + metrics.margin,
            self.game.palette.muted,
            hero_width,
        )
        self.game.draw_text_left(
            heading,
            metrics.font_normal,
            hero_x,
            hero.y + metrics.margin + metrics.font_normal + metrics.gap,
            self.game.palette.text,
            hero_width,
        )
        self._draw_wrapped_text(
            note,
            metrics.font_small,
            hero_x,
            hero.y + metrics.margin + metrics.font_normal * 3,
            hero_width,
            max_lines=3,
            color=self.game.palette.muted,
        )

        levels_panel = self._draw_dashboard_panel(layout.levels, accent=self.game.palette.info)
        x = levels_panel.x + metrics.margin
        width = levels_panel.width - metrics.margin * 2
        y = levels_panel.y + metrics.margin
        self.game.draw_text_left(self.tr("training_reported_progress"), metrics.font_normal, x, y, self.game.palette.text, width)
        y += metrics.font_normal + metrics.gap
        levels = progress_levels(kind, telemetry)
        if not levels:
            self._draw_wrapped_text(
                "The trainer has not emitted a trustworthy completed/total counter yet.",
                metrics.font_small,
                x,
                y,
                width,
                max_lines=3,
                color=self.game.palette.muted,
            )
        for label, value, ratio in levels:
            label = self._localized_telemetry_text(label)
            self.game.draw_text_left(label, metrics.font_small, x, y, self.game.palette.text, width)
            y += metrics.font_small
            self.game.draw_text_left(value, metrics.font_caption, x, y, self.game.palette.muted, width)
            y += metrics.font_small
            bar = pg.Rect(x, y, width, max(9, metrics.gap))
            if ratio is None:
                pg.draw.rect(self.game.display, self.game.palette.disabled, bar, border_radius=RADIUS_SM)
                marker = max(12, bar.width // 5)
                offset = (pg.time.get_ticks() // 12) % max(1, bar.width + marker) - marker
                pg.draw.rect(
                    self.game.display,
                    self.game.palette.hover,
                    (bar.x + offset, bar.y, marker, bar.height),
                    border_radius=RADIUS_SM,
                )
            else:
                self._draw_dashboard_bar(bar, ratio, status_color)
            y += bar.height + metrics.gap * 2

        timing_panel = self._draw_dashboard_panel(layout.timing, accent=self.game.palette.info)
        x = timing_panel.x + metrics.margin
        width = timing_panel.width - metrics.margin * 2
        y = timing_panel.y + metrics.margin
        self.game.draw_text_left(self.tr("training_time_compute"), metrics.font_normal, x, y, self.game.palette.text, width)
        y += metrics.font_normal + metrics.gap * 2
        facts = (
            (self.tr("training_elapsed"), self._duration_label(telemetry.elapsed_seconds)),
            (
                self.tr("training_estimated_remaining"),
                eta_label(telemetry, self._duration_label)
                if destination == ArenaDestination.PROGRESS
                else "—",
            ),
            (self.tr("training_workers"), str(telemetry.workers or self.tr("training_not_reported"))),
        )
        for label, value in facts:
            self.game.draw_text_left(label, metrics.font_small, x, y, self.game.palette.muted, width // 2)
            self.game.draw_text_left(value, metrics.font_small, x + width // 2, y, self.game.palette.text, width // 2)
            y += metrics.font_normal * 2
        self._draw_wrapped_text(
            self.tr("training_eta_note"),
            metrics.font_caption,
            x,
            y,
            width,
            max_lines=4,
            color=self.game.palette.muted,
        )

        events_panel = self._draw_dashboard_panel(layout.events, accent=self.game.palette.success)
        x = events_panel.x + metrics.margin
        width = events_panel.width - metrics.margin * 2
        y = events_panel.y + metrics.margin
        self.game.draw_text_left(self.tr("training_latest_events"), metrics.font_normal, x, y, self.game.palette.text, width)
        y += metrics.font_normal + metrics.gap
        events = telemetry.recent_events
        if not events:
            self.game.draw_text_left(
                self.tr("training_waiting_events"),
                metrics.font_small,
                x,
                y,
                self.game.palette.muted,
                width,
            )
        event_row_height = max(16, metrics.font_normal)
        event_capacity = max(
            1,
            (events_panel.bottom - metrics.margin - y) // event_row_height,
        )
        for timestamp, event in events[-event_capacity:]:
            self.game.draw_text_left(
                f"{timestamp or '—'}  {self._localized_telemetry_text(event)}",
                metrics.font_caption,
                x,
                y,
                self.game.palette.text,
                width,
            )
            y += event_row_height

        self.game.display.set_clip(None)
        self._draw_dashboard_scrollbar(layout.viewport)
        self._draw_progress_footer(layout.footer, destination)

    def _draw_mission_placeholder(self, telemetry, kind):
        self.draw_background()
        mission = {
            TrainingKind.PLAYER_DECK.value: "Evolve deck v1",
            TrainingKind.COUNTER_V2.value: "Evolve counter v2",
            TrainingKind.DECK_BUILDER.value: "Deck evolution v1",
            TrainingKind.DECK_POOL_V2.value: "Deck evolution v2",
        }.get(kind, "Training mission")
        item = self.dashboard_item
        identity = getattr(item, "job_id", getattr(item, "run_id", "Training run"))
        status = str(getattr(item, "status", telemetry.status) or "pending")
        progress = (
            f" · GEN {telemetry.generation}/{telemetry.total_generations}"
            if telemetry.total_generations > 0 and status == "running"
            else ""
        )
        self.draw_title(
            "Training Arena",
            f"{mission} · {status.upper()}{progress}",
        )
        metrics = self.game.layout
        footer = RectSpec(
            metrics.margin,
            metrics.height - metrics.margin - metrics.target_height,
            metrics.width - metrics.margin * 2,
            metrics.target_height,
        )
        content = RectSpec(
            metrics.margin,
            metrics.margin + metrics.font_large + metrics.font_small + metrics.gap * 3,
            metrics.width - metrics.margin * 2,
            max(1, footer.y - metrics.gap - (metrics.margin + metrics.font_large + metrics.font_small + metrics.gap * 3)),
        )
        panel = self._draw_dashboard_panel(content, accent=self.game.palette.accent)
        self.game.draw_text(
            mission,
            metrics.font_large,
            panel.centerx,
            panel.centery - metrics.font_large,
            self.game.palette.text,
        )
        self.game.draw_text(
            identity,
            metrics.font_small,
            panel.centerx,
            panel.centery,
            self.game.palette.muted,
        )
        self.game.draw_text(
            "Detailed view coming next",
            metrics.font_normal,
            panel.centerx,
            panel.centery + metrics.font_large,
            self.game.palette.accent,
        )
        self.dashboard_scroll = 0
        self.dashboard_max_scroll = 0
        self._draw_mission_footer(footer)

    def draw_training_dashboard(
        self,
        telemetry: TrainingTelemetry | None = None,
        insights: TrainingInsights | None = None,
    ):
        """Draw the game-like Training Arena without opening scientific results."""
        self.draw_background()
        telemetry = telemetry or self._dashboard_telemetry()
        insights = insights or self.dashboard_insights
        kind = self._dashboard_kind(insights)
        destination = self._arena_destination()
        if destination != ArenaDestination.RESULTS:
            self._draw_training_progress(telemetry, destination)
            return
        if kind in COUNTER_KIND_VALUES:
            detail = insights.counter if insights is not None else None
            self._draw_counter_dashboard(telemetry, detail)
            self._draw_adoption_overlay()
            return
        if kind == TrainingKind.MATCHUP_EVALUATION.value:
            detail = insights.matchup if insights is not None else None
            self._draw_matchup_dashboard(telemetry, detail)
            return
        if kind in {
            TrainingKind.DECK_BUILDER.value,
            TrainingKind.DECK_POOL_V2.value,
        }:
            detail = insights.evolution if insights is not None else None
            self._draw_evolution_dashboard(telemetry, detail)
            self._draw_adoption_overlay()
            return
        item = self.dashboard_item
        title = (
            f"{item.run_id} · {item.title}"
            if isinstance(item, TrainingRunSummary)
            else getattr(item, "job_id", "Training Arena")
        )
        if insights is not None and insights.subject:
            title = insights.subject
        self.draw_title("Training Arena", title)
        layout = training_dashboard_layout(self.game.layout)
        self.dashboard_buttons = []
        self._draw_dashboard_navigation(layout, insights)
        if self.dashboard_page == 1:
            self._draw_performance_page(layout, insights)
            self._draw_dashboard_footer(layout)
            return
        if self.dashboard_page == 2:
            if self._dashboard_kind(insights) in {
                TrainingKind.PLAYER_DECK.value,
                TrainingKind.COUNTER_V2.value,
                TrainingKind.MATCHUP_EVALUATION.value,
            }:
                self._draw_evaluation_page(layout, insights)
            else:
                self._draw_matchups_page(layout, insights)
            self._draw_dashboard_footer(layout)
            return
        if self.dashboard_page == 3:
            self._draw_conclusions_page(layout, insights)
            self._draw_dashboard_footer(layout)
            return
        hero = self._draw_dashboard_panel(layout["hero"], accent=self.game.palette.accent)
        trail = self._draw_dashboard_panel(layout["trail"])
        systems = self._draw_dashboard_panel(layout["systems"])
        metrics = self.game.layout
        progress = self._training_progress(telemetry)
        status_color = {
            "running": self.game.palette.accent,
            "completed": self.game.palette.success,
            "failed": self.game.palette.danger,
        }.get(telemetry.status, self.game.palette.muted)

        status_rect = pg.Rect(
            hero.x + metrics.gap,
            hero.y + metrics.gap,
            min(hero.width - metrics.gap * 2, 150),
            max(24, metrics.target_height // 2),
        )
        pg.draw.rect(self.game.display, self.game.palette.panel_alt, status_rect, border_radius=RADIUS_LG)
        pg.draw.rect(self.game.display, status_color, status_rect, BORDER, border_radius=RADIUS_LG)
        self.game.draw_text(
            telemetry.status.upper(),
            metrics.font_caption,
            status_rect.centerx,
            status_rect.centery,
            status_color,
        )

        ring_center = (hero.centerx, hero.centery + metrics.gap)
        radius = max(34, min(hero.width // 4, hero.height // 4))
        ring = pg.Rect(
            ring_center[0] - radius,
            ring_center[1] - radius,
            radius * 2,
            radius * 2,
        )
        pg.draw.arc(self.game.display, self.game.palette.disabled, ring, 0, math.tau, 10)
        if progress:
            pg.draw.arc(
                self.game.display,
                status_color,
                ring,
                -math.pi / 2,
                -math.pi / 2 + math.tau * progress,
                10,
            )
        self.game.draw_text(
            f"{round(progress * 100)}%",
            metrics.font_large,
            ring_center[0],
            ring_center[1] - metrics.font_small // 2,
            status_color,
        )
        generation_label = (
            f"CHECKPOINT GEN {telemetry.checkpoint_generation}"
            if telemetry.phase == "checkpoint_evaluation" and telemetry.checkpoint_generation
            else f"GEN {telemetry.generation} / {telemetry.total_generations}"
            if telemetry.total_generations
            else f"GEN {telemetry.generation}"
        )
        self.game.draw_text(
            generation_label,
            metrics.font_small,
            ring_center[0],
            ring_center[1] + metrics.font_large // 2,
            self.game.palette.muted,
        )
        self.game.draw_text(
            self._phase_label(telemetry.phase).upper(),
            metrics.font_caption,
            hero.centerx,
            hero.bottom - metrics.gap,
            self.game.palette.muted,
        )

        self.game.draw_text_left(
            "EVOLUTION TRAIL",
            metrics.font_normal,
            trail.x + metrics.margin,
            trail.y + metrics.margin,
            self.game.palette.text,
            trail.width - metrics.margin * 2,
            heading=True,
        )
        score_label = (
            f"Best recorded fitness {telemetry.best_score:.1f}"
            if telemetry.best_score is not None
            else "Fitness data pending"
        )
        self.game.draw_text_left(
            score_label,
            metrics.font_small,
            trail.x + metrics.margin,
            trail.y + metrics.margin + metrics.font_normal + 4,
            self.game.palette.accent,
            trail.width - metrics.margin * 2,
        )
        graph = pg.Rect(
            trail.x + metrics.margin,
            trail.y + metrics.margin + metrics.font_normal + metrics.font_small + metrics.gap,
            trail.width - metrics.margin * 2,
            max(1, trail.height - metrics.margin * 2 - metrics.font_normal - metrics.font_small - metrics.gap),
        )
        for index in range(1, 5):
            y = graph.y + graph.height * index // 5
            pg.draw.line(
                self.game.display,
                self.game.palette.panel_alt,
                (graph.x, y),
                (graph.right, y),
                1,
            )
        history = list(telemetry.fitness_history)
        if len(history) >= 2:
            values = [value for _, value in history]
            low, high = min(values), max(values)
            span = max(1.0, high - low)
            points = [
                (
                    graph.x + round(index * graph.width / max(1, len(history) - 1)),
                    graph.bottom - round((value - low) / span * graph.height),
                )
                for index, (_, value) in enumerate(history)
            ]
            pg.draw.lines(self.game.display, self.game.palette.hover, False, points, 8)
            pg.draw.lines(self.game.display, self.game.palette.accent, False, points, 3)
            for point in points:
                pg.draw.circle(self.game.display, self.game.palette.background, point, 6)
                pg.draw.circle(self.game.display, self.game.palette.accent, point, 4)
        else:
            pulse_y = graph.centery
            pg.draw.line(
                self.game.display,
                self.game.palette.hover,
                (graph.x, pulse_y),
                (graph.right, pulse_y),
                5,
            )
            pg.draw.circle(
                self.game.display,
                self.game.palette.accent,
                (graph.x + round(graph.width * progress), pulse_y),
                7,
            )
            self.game.draw_text(
                "Awaiting the next champion signal",
                metrics.font_small,
                graph.centerx,
                graph.centery + metrics.font_normal,
                self.game.palette.muted,
            )

        inner = systems.inflate(-metrics.margin * 2, -metrics.gap * 2)
        column_width = inner.width // 3
        columns = [
            pg.Rect(inner.x + index * column_width, inner.y, column_width, inner.height)
            for index in range(3)
        ]
        self.game.draw_text_left(
            "GENERATION PROGRESS",
            metrics.font_small,
            columns[0].x,
            columns[0].y + metrics.font_small // 2,
            self.game.palette.muted,
            columns[0].width - metrics.gap,
            heading=True,
        )
        gate_y = columns[0].centery
        gate_gap = max(2, metrics.gap // 3)
        gate_width = max(3, (columns[0].width - metrics.gap - gate_gap * 9) // 10)
        for index in range(10):
            rect = pg.Rect(
                columns[0].x + index * (gate_width + gate_gap),
                gate_y,
                gate_width,
                max(10, metrics.target_height // 3),
            )
            color = self.game.palette.accent if (index + 1) / 10 <= progress else self.game.palette.disabled
            pg.draw.rect(self.game.display, color, rect, border_radius=RADIUS_TRACK)

        self.game.draw_text_left(
            "CURRENT BATCH",
            metrics.font_small,
            columns[1].x + metrics.gap,
            columns[1].y + metrics.font_small // 2,
            self.game.palette.muted,
            columns[1].width - metrics.gap * 2,
            heading=True,
        )
        round_ratio = (
            telemetry.round_completed / telemetry.round_total
            if telemetry.round_total
            else progress
        )
        pulse_rect = pg.Rect(
            columns[1].x + metrics.gap,
            columns[1].centery,
            columns[1].width - metrics.gap * 2,
            max(14, metrics.target_height // 3),
        )
        self._draw_dashboard_bar(pulse_rect, round_ratio, self.game.palette.success)
        pulse_label = (
            f"{telemetry.round_completed} / {telemetry.round_total} battles"
            if telemetry.round_total
            else f"{telemetry.genome_count} contenders"
            if telemetry.genome_count
            else "Preparing game queue"
        )
        self.game.draw_text(
            pulse_label,
            metrics.font_caption,
            columns[1].centerx,
            pulse_rect.bottom + metrics.gap,
            self.game.palette.text,
        )

        self.game.draw_text_left(
            "RUN TIME",
            metrics.font_small,
            columns[2].x + metrics.gap,
            columns[2].y + metrics.font_small // 2,
            self.game.palette.muted,
            columns[2].width - metrics.gap * 2,
            heading=True,
        )
        shown_workers = min(8, telemetry.workers)
        crew_y = columns[2].centery + metrics.gap // 2
        for index in range(max(1, shown_workers)):
            x = columns[2].x + metrics.gap * 2 + index * max(12, metrics.gap * 2)
            if x > columns[2].right - metrics.gap:
                break
            pg.draw.circle(
                self.game.display,
                status_color if index < shown_workers else self.game.palette.disabled,
                (x, crew_y),
                max(4, metrics.gap // 2),
            )
        crew_label = f"Elapsed {self._duration_label(telemetry.elapsed_seconds)}"
        if telemetry.eta_seconds is not None and telemetry.status == "running":
            crew_label = f"ETA {self._duration_label(telemetry.eta_seconds)} · {telemetry.workers} workers"
        elif telemetry.workers:
            crew_label += f" · {telemetry.workers} workers"
        self.game.draw_text(
            crew_label,
            metrics.font_caption,
            columns[2].centerx,
            systems.bottom - metrics.gap,
            self.game.palette.text,
        )

        self._draw_dashboard_footer(layout)
