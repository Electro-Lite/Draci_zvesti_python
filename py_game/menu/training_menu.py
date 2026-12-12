"""The Training Arena menu: setup, run library, results and launch lifecycle."""

from __future__ import annotations

import queue
import sqlite3
import subprocess
import threading
from dataclasses import replace
from typing import TYPE_CHECKING

import pygame as pg

from py_game.menu.base_menu import Menu
from py_game.training_service import (
    TrainingKind,
    TrainingInsights,
    TrainingJob,
    TrainingRunSummary,
    TrainingService,
)
from utils.database_utils import DBUtil
from cards.card_type import CardType
from py_game.ui.layout import RectSpec
from py_game.ui.training_cockpit import TrainingCockpitState
from py_game.ui.training_runs import run_title
from py_game.ui.widgets import TextInput
from py_game.training_lifecycle import PARTIAL_RESULT_STATUSES, ResultArtifactStatus
from py_game.menu.training_screens.setup import SetupScreen
from py_game.menu.training_screens.run_library import RunLibraryScreen
from py_game.menu.training_screens.advanced import AdvancedConfigScreen
from py_game.menu.training_screens.guide import GuideScreen
from py_game.menu.training_screens.dashboard import DashboardScreen
from py_game.menu.training_screens.pages import DashboardPages
from py_game.menu.training_screens.counter import CounterScreen
from py_game.menu.training_screens.matchup import MatchupScreen
from py_game.menu.training_screens.evolution import EvolutionScreen


if TYPE_CHECKING:
    from py_game.game import Game


class TrainingMenu(SetupScreen, RunLibraryScreen, AdvancedConfigScreen, GuideScreen, DashboardScreen, DashboardPages, CounterScreen, MatchupScreen, EvolutionScreen, Menu):
    """Professor-facing setup, monitoring, and compact result browser."""

    PLAYER_GENERATIONS = [10, 25, 40, 65]
    BUILDER_GENERATIONS = [35, 50, 65]
    WORKERS = [4, 8, 12]
    MATCH_COUNTS = [4, 8, 12]
    HOLDOUT_COUNTS = [5, 10, 20]
    EVALUATION_GAMES = [100, 1_000, 2_000]
    BUILDER_DASHBOARD_PAGES = ("Overview", "Population", "Matchups", "Conclusions")
    PLAYER_DASHBOARD_PAGES = ("Overview", "Learning", "Evaluation", "Conclusions")
    DASHBOARD_PAGES = BUILDER_DASHBOARD_PAGES
    SEED_SETS = [
        (104729,),
        (400009,),
        (400009, 450001, 500009, 550007),
    ]
    def __init__(self, game: "Game"):
        super().__init__(game)
        self.previous_menu = None
        self.service = getattr(game, "training_service", None) or TrainingService()
        self.view = "setup"
        self.selected = 0
        self.deck_options = DBUtil().get_all_deck_options()
        self.deck_ids = [deck_id for deck_id, _name in self.deck_options]
        self.training_cards = tuple(
            sorted(
                (
                    card
                    for card in DBUtil().get_all_cards()
                    if card.type == CardType.PLAYER
                ),
                key=lambda card: (card.name.casefold(), str(card.id)),
            )
        )
        self.cockpit = TrainingCockpitState(self.deck_ids, self.training_cards, self.game.language)
        self.setup_focus_key = "mission_counter"
        self.setup_scroll = 0
        self.setup_layout = None
        self.setup_edit_key = None
        self.setup_edit_original = ""
        self.setup_edit_original_preset = None
        self.setup_edit_original_auto_label = False
        self.setup_picker_key = None
        self.setup_picker_index = 0
        self.setup_picker_page = 0
        self.setup_review_open = False
        self.setup_review_request = None
        self.setup_review_selected = 0
        self.setup_starting = False
        self.message = ""
        self.message_color = self.game.WHITE
        self.jobs = []
        self.database_runs = []
        self._linked_database_run_ids = set()
        self.last_refresh = 0
        self._refresh_results = queue.Queue()
        self._refresh_thread = None
        self._launch_results = queue.Queue()
        self._launch_thread = None
        self._stop_results = queue.Queue()
        self._stop_thread = None
        self._pause_results = queue.Queue()
        self._pause_thread = None
        self._delete_results = queue.Queue()
        self._delete_thread = None
        self._visible_offset = 0
        self.run_search = TextInput(max_length=64)
        self.run_search_rect = RectSpec(0, 0, 0, 0)
        self.run_sort_index = 0
        self.run_sort_descending = True
        self.run_page = 0
        self.run_selected = 0
        self.run_buttons = []
        self._last_click = (None, 0)
        self.run_page_items = []
        self.run_filter_status_index = 0
        self.run_filter_mission_index = 0
        self.run_filter_origin_index = 0
        self.run_filter_started_index = 0
        self.run_filter_generations_index = 0
        self.run_filter_open = False
        self.run_filter_selected = 0
        self.run_filter_pending_status = 0
        self.run_filter_pending_mission = 0
        self.run_filter_pending_origin = 0
        self.run_filter_pending_started = 0
        self.run_filter_pending_generations = 0
        self.run_filter_buttons = []
        self.dashboard_item = None
        self.dashboard_action = 0
        self.dashboard_page = 0
        self.dashboard_telemetry = None
        self.dashboard_insights = None
        self.dashboard_buttons = []
        self.dashboard_scroll = 0
        self.dashboard_max_scroll = 0
        self.dashboard_watching_live = False
        self.dashboard_results_opened = False
        self.dashboard_artifact_status = None
        self.counter_candidate_key = None
        self.counter_candidate_scroll = 0
        self.counter_candidate_keys = ()
        self.counter_candidate_rects = []
        self.counter_candidate_viewport = None
        self.counter_candidate_capacity = 1
        self.counter_focus = "candidates"
        self.evolution_selected_deck_id = None
        self.evolution_generation_filter = None
        self.evolution_deck_scroll = 0
        self.evolution_deck_keys = ()
        self.evolution_deck_rects = []
        self.evolution_deck_viewport = None
        self.evolution_focus = "decks"
        self.adoption_source = None
        self.adoption_input = TextInput(max_length=32)
        self.adoption_error = ""
        self.adoption_conflict_id = None
        self.adoption_receipt = None
        self.adoption_buttons = []
        self.adoption_action = 1
        self._insight_results = queue.Queue()
        self._insight_thread = None
        self.about_page = 0
        self.about_buttons = []
        self.advanced_overrides = {kind: {} for kind in TrainingKind}
        self.advanced_editor = None
        self.advanced_buttons = []
        self.advanced_field_rects = []
        self.advanced_dialog = None
        self.advanced_name_input = TextInput(max_length=48)
        self.advanced_named_page = 0
        self.advanced_named_selected = 0
        self.advanced_message = ""
        self._dashboard_last_refresh = -1000
        self._refresh_runs(force=True)

    @property
    def kind(self):
        return self.cockpit.kind

    def _mission_label(self, kind):
        if kind == TrainingKind.PLAYER_DECK or kind == TrainingKind.PLAYER_DECK.value:
            return self.tr("mission_counter_v1")
        if kind == TrainingKind.COUNTER_V2 or kind == TrainingKind.COUNTER_V2.value:
            return self.tr("mission_counter_v2")
        if kind == TrainingKind.MATCHUP_EVALUATION or kind == TrainingKind.MATCHUP_EVALUATION.value:
            return self.tr("mission_matchup")
        if kind == TrainingKind.DECK_BUILDER or kind == TrainingKind.DECK_BUILDER.value:
            return self.tr("mission_deck_v1")
        if kind == TrainingKind.DECK_POOL_V2 or kind == TrainingKind.DECK_POOL_V2.value:
            return self.tr("mission_deck_v2")
        return self.tr("training_title")

    def _preset_display_label(self, label):
        return {
            "Quick exploratory": self.tr("training_quick"),
            "Quick check": self.tr("training_quick_check"),
            "Balanced": self.tr("training_balanced"),
            "Deep study": self.tr("training_deep"),
            "Custom": self.tr("training_custom"),
        }.get(label, label)

    def _status_display_label(self, status):
        return {
            "failed": self.tr("training_status_failed"),
            "paused": self.tr("training_status_paused"),
            "completed": self.tr("training_status_completed"),
            "running": self.tr("training_status_running"),
            "cancelled": self.tr("training_status_cancelled"),
            "canceled": self.tr("training_status_cancelled"),
            "pending": self.tr("training_available"),
        }.get(str(status).lower(), str(status))

    def _localized_telemetry_text(self, value):
        text = self.translate(str(value))
        if getattr(self.game.language, "code", "en") != "cs":
            return text
        replacements = (
            ("Partial Evolution evidence verified", self.tr("training_partial_verified")),
            ("stored decks", self.tr("training_stored_decks")),
            ("scored pairings", self.tr("training_scored_pairings")),
            ("Outer generations", self.tr("training_outer_generations_label")),
            ("Current deck-pairing queue", self.tr("training_pairing_queue")),
            ("Deck evolution", self.tr("evolution_title")),
            ("Failed", self.tr("training_status_failed").capitalize()),
        )
        for source, target in replacements:
            text = text.replace(source, target)
        return text

    def _fitted_text_size(self, text, preferred_size, max_width, minimum=8):
        """Choose the largest font size whose rendered text fits max_width."""
        size = max(minimum, int(preferred_size))
        while (
            size > minimum
            and pg.font.Font(self.game.font_name, size).size(str(text))[0]
            > max_width
        ):
            size -= 1
        return size

    def _refresh_runs(self, force=False):
        while True:
            try:
                result = self._refresh_results.get_nowait()
            except queue.Empty:
                break
            if result[0] == "ok":
                (
                    _,
                    self.jobs,
                    self.database_runs,
                    self._linked_database_run_ids,
                ) = result
                if self.dashboard_item is not None:
                    if isinstance(self.dashboard_item, TrainingRunSummary):
                        replacement = next(
                            (
                                run
                                for run in self.database_runs
                                if run.run_id == self.dashboard_item.run_id
                            ),
                            None,
                        )
                    else:
                        replacement = next(
                            (
                                job
                                for job in self.jobs
                                if job.job_id == self.dashboard_item.job_id
                            ),
                            None,
                        )
                    if replacement is not None:
                        previous_status = str(
                            getattr(self.dashboard_item, "status", "") or ""
                        ).lower()
                        self.dashboard_item = replacement
                        self.dashboard_telemetry = None
                        replacement_status = str(
                            getattr(replacement, "status", "") or ""
                        ).lower()
                        if (
                            replacement_status == "completed"
                            and previous_status != "completed"
                        ):
                            self.dashboard_artifact_status = None
                            self.dashboard_insights = None
                        if replacement_status in {
                            "completed",
                            *PARTIAL_RESULT_STATUSES,
                        }:
                            self._start_insight_refresh(replacement)
            else:
                self.message = self.tr("training_refresh_failed", error=self.translate(str(result[1])))
                self.message_color = self.game.palette.danger

        now = pg.time.get_ticks()
        if not force and now - self.last_refresh < 2000:
            return
        if self._refresh_thread is not None and self._refresh_thread.is_alive():
            return
        self.last_refresh = now

        def refresh():
            try:
                jobs = self.service.jobs()
                linked_database_run_ids = set()
                for job in jobs:
                    database_id = self.service.job_database_run_id(job)
                    if database_id is not None:
                        linked_database_run_ids.add(f"DB {database_id}")
                self._refresh_results.put(
                    (
                        "ok",
                        jobs,
                        self.service.recent_database_runs(),
                        linked_database_run_ids,
                    )
                )
            except (OSError, RuntimeError, TimeoutError) as error:
                self._refresh_results.put(("error", str(error)))

        self._refresh_thread = threading.Thread(
            target=refresh,
            name="training-status-refresh",
            daemon=True,
        )
        self._refresh_thread.start()

    def _launch(self):
        if self._launch_thread is not None and self._launch_thread.is_alive():
            self.message = self.tr("training_launch_in_progress")
            self.message_color = self.game.palette.accent
            return
        validation = self.cockpit.validate()
        if validation.request is None:
            self.message = next(iter(validation.errors.values()), self.tr("training_fix_highlighted"))
            self.message_color = self.game.palette.danger
            return
        try:
            self.setup_review_request = replace(
                validation.request,
                neat_config_overrides=getattr(self, "advanced_overrides", {}).get(
                    self.kind, {}
                ),
            )
            self.setup_review_request.validate()
        except ValueError as error:
            self.message = self.translate(str(error))
            self.message_color = self.game.palette.danger
            return
        self.setup_review_open = True
        self.setup_review_selected = 0

    def _start_training(self, request):
        if self._launch_thread is not None and self._launch_thread.is_alive():
            self.message = self.tr("training_launch_in_progress")
            self.message_color = self.game.palette.accent
            return
        try:
            request.validate()
        except ValueError as error:
            self.setup_review_open = False
            self.message = self.translate(str(error))
            self.message_color = self.game.palette.danger
            return
        self.message = self.tr("training_starting")
        self.message_color = self.game.palette.muted
        self.setup_starting = True

        def launch():
            try:
                self._launch_results.put(("ok", self.service.start(request)))
            except (ValueError, RuntimeError, OSError) as error:
                self._launch_results.put(("error", str(error)))

        self._launch_thread = threading.Thread(
            target=launch,
            name="training-launch",
            daemon=True,
        )
        self._launch_thread.start()

    def _consume_launch_result(self):
        try:
            status, value = self._launch_results.get_nowait()
        except queue.Empty:
            return
        self.setup_starting = False
        if status == "error":
            self.setup_review_open = False
            self.message = self.translate(str(value))
            self.message_color = self.game.palette.danger
            return
        self.setup_review_open = False
        self.setup_review_request = None
        self.message = self.tr("training_started", job=value.job_id)
        self.message_color = self.game.palette.success
        self._activate_run(value, watched_live=True)
        self._refresh_runs(force=True)

    def _can_stop_dashboard_job(self):
        item = self.dashboard_item
        return (
            isinstance(item, TrainingJob)
            and self.service.can_stop(item)
            and not (self._stop_thread is not None and self._stop_thread.is_alive())
        )

    def _stop_dashboard_job(self):
        if not self._can_stop_dashboard_job():
            return
        job = self.dashboard_item
        if not self.confirm_action(
            self.tr("training_stop_title"),
            (
                job.job_id,
                self.tr("training_stop_detail_process"),
                self.tr("training_stop_detail_kept"),
            ),
            confirm_label=self.tr("training_stop"),
            destructive=True,
        ):
            return
        self.message = self.tr("training_stopping_safely")
        self.message_color = self.game.palette.muted
        job.status = "stopping"
        self.dashboard_telemetry = None

        def stop():
            try:
                self._stop_results.put(("ok", self.service.stop_job(job)))
            except (OSError, RuntimeError, TimeoutError) as error:
                self._stop_results.put(("error", str(error)))

        self._stop_thread = threading.Thread(
            target=stop,
            name="training-stop",
            daemon=True,
        )
        self._stop_thread.start()

    def _consume_stop_result(self):
        try:
            status, value = self._stop_results.get_nowait()
        except queue.Empty:
            return
        if status == "error":
            self.message = self.tr("training_stop_failed", error=self.translate(str(value)))
            self.message_color = self.game.palette.danger
            return
        if value is None:
            self.message = self.tr("training_already_finished")
            self.message_color = self.game.palette.muted
            return
        if (
            isinstance(self.dashboard_item, TrainingJob)
            and self.dashboard_item.job_id == value.job_id
        ):
            self.dashboard_item = value
            self.dashboard_telemetry = None
            self.dashboard_results_opened = False
            self.dashboard_artifact_status = None
            self.dashboard_insights = None
            self._start_insight_refresh(value)
        self.message = self.tr("training_stopped_kept")
        self.message_color = self.game.palette.accent
        self._refresh_runs(force=True)

    def _delete_selected_run(self):
        if self._delete_thread is not None and self._delete_thread.is_alive():
            return
        if not self.run_page_items:
            return
        item = self.run_page_items[
            min(self.run_selected, len(self.run_page_items) - 1)
        ]
        status = str(getattr(item, "status", "") or "").lower()
        if status in {"pending", "running", "pausing", "stopping"}:
            self.message = self.tr("training_delete_stop_first")
            self.message_color = self.game.palette.danger
            return
        label = self._run_library_label(item)
        if not self.confirm_action(
            self.tr("training_delete_title"),
            (
                label,
                self.tr("training_delete_detail_data"),
                self.tr("training_delete_detail_decks"),
            ),
            confirm_label=self.tr("training_delete_confirm"),
        ):
            return
        self.message = self.tr("training_deleting")
        self.message_color = self.game.palette.muted

        def delete():
            try:
                result = self.service.delete_run(item)
                self._delete_results.put(("ok", item, result))
            except (OSError, RuntimeError, sqlite3.Error) as error:
                self._delete_results.put(("error", item, str(error)))

        self._delete_thread = threading.Thread(
            target=delete,
            name="training-delete",
            daemon=True,
        )
        self._delete_thread.start()

    def _consume_delete_result(self):
        try:
            status, item, value = self._delete_results.get_nowait()
        except queue.Empty:
            return
        if status == "error":
            self.message = self.tr("training_delete_failed", error=self.translate(str(value)))
            self.message_color = self.game.palette.danger
            return
        if self.dashboard_item is item:
            self.dashboard_item = None
            self.view = "runs"
        self.run_selected = max(0, self.run_selected - 1)
        self.message = self.tr("training_deleted")
        self.message_color = self.game.palette.accent
        self.last_refresh = -1000
        self._refresh_runs(force=True)

    def _toggle_pause_dashboard_job(self):
        item = self.dashboard_item
        if not isinstance(item, TrainingJob):
            return
        if self._pause_thread is not None and self._pause_thread.is_alive():
            return
        try:
            if self.service.can_resume(item):
                self.service.resume_job(item)
                self.message = self.tr("training_resumed", generation=item.paused_generation)
                self.message_color = self.game.palette.accent
                self.dashboard_telemetry = None
                self._refresh_runs(force=True)
                return
        except (OSError, RuntimeError) as error:
            self.message = self.tr("training_resume_failed", error=self.translate(str(error)))
            self.message_color = self.game.palette.danger
            return
        checkpoint = self.service.pause_checkpoint(item)
        if not self.service.can_pause(item) or checkpoint is None:
            return
        generation, seed = checkpoint
        if not self.confirm_action(
            self.tr("training_pause_title"),
            (
                self.tr("training_pause_detail_resume", generation=generation, seed=seed),
                self.tr("training_pause_detail_discard"),
                self.tr("training_pause_detail_restart"),
            ),
            confirm_label=self.tr("training_pause_confirm"),
        ):
            return
        self.message = self.tr("training_pausing")
        self.message_color = self.game.palette.muted

        def pause():
            try:
                self._pause_results.put(("ok", self.service.pause_job(item)))
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                self._pause_results.put(("error", str(error)))

        self._pause_thread = threading.Thread(
            target=pause,
            name="training-checkpoint-pause",
            daemon=True,
        )
        self._pause_thread.start()

    def _consume_pause_result(self):
        try:
            status, value = self._pause_results.get_nowait()
        except queue.Empty:
            return
        if status == "error":
            self.message = self.tr("training_pause_failed", error=self.translate(str(value)))
            self.message_color = self.game.palette.danger
            return
        if (
            isinstance(self.dashboard_item, TrainingJob)
            and self.dashboard_item.job_id == value.job_id
        ):
            self.dashboard_item = value
            self.dashboard_telemetry = None
            self.dashboard_results_opened = False
            self.dashboard_artifact_status = None
            self.dashboard_insights = None
            self._start_insight_refresh(value)
        self.message = self.tr("training_paused_at", generation=value.paused_generation)
        self.message_color = self.game.palette.accent
        self._refresh_runs(force=True)

    def _start_insight_refresh(self, item):
        if self._insight_thread is not None and self._insight_thread.is_alive():
            return
        item_key = getattr(item, "run_id", getattr(item, "job_id", ""))

        def analyze():
            try:
                artifact = self.service.result_artifact_status(item)
                if not artifact.ready:
                    self._insight_results.put(
                        ("artifact", item_key, artifact, None)
                    )
                    return
                insights = (
                    self.service.database_insights(item)
                    if isinstance(item, TrainingRunSummary)
                    else self.service.job_insights(item)
                )
                self._insight_results.put(("ok", item_key, artifact, insights))
            except (OSError, RuntimeError, ValueError, sqlite3.Error) as error:
                self._insight_results.put(("error", item_key, None, str(error)))

        self._insight_thread = threading.Thread(
            target=analyze,
            name="training-insight-analysis",
            daemon=True,
        )
        self._insight_thread.start()

    def _consume_insight_result(self):
        try:
            status, item_key, artifact, value = self._insight_results.get_nowait()
        except queue.Empty:
            return
        current_key = getattr(
            self.dashboard_item,
            "run_id",
            getattr(self.dashboard_item, "job_id", ""),
        )
        if item_key != current_key:
            return
        if artifact is not None:
            self.dashboard_artifact_status = artifact
        if status == "ok":
            self.dashboard_insights = value
        elif status == "artifact":
            self.dashboard_insights = None
        else:
            self.dashboard_artifact_status = ResultArtifactStatus.invalid(
                f"Results could not be loaded: {value}"
            )
            self.dashboard_insights = TrainingInsights(
                conclusions=(f"Analytics could not be loaded: {value}",)
            )

    def _return(self):
        self.return_to_previous()

    DOUBLE_CLICK_MS = 400

    def _is_double_click(self, key):
        """True when this click repeats the previous one on the same item quickly.

        pygame 2 events carry no click count, so the timing is tracked here.
        """
        now = pg.time.get_ticks()
        previous_key, previous_time = self._last_click
        repeated = key == previous_key and now - previous_time <= self.DOUBLE_CLICK_MS
        self._last_click = (None, 0) if repeated else (key, now)
        return repeated

    def check_input(self):
        if self.view == "advanced":
            self._check_advanced_input()
            return
        if self.view == "setup":
            self._check_setup_input()
            return
        if self.view == "about":
            self._check_about_input()
            return
        if self.view == "dashboard":
            self._check_dashboard_input()
            return
        rows = self._rows()
        if self.game.BACK_KEY:
            if self.view == "runs":
                self.view = "setup"
                self.selected = 0
            else:
                self._return()
            return
        if self.game.UP_KEY:
            self.selected = (self.selected - 1) % len(rows)
        if self.game.DOWN_KEY:
            self.selected = (self.selected + 1) % len(rows)
        if self.game.LEFT_KEY and self.view == "setup":
            self._edit_setup_value(rows[self.selected][1], -1)
        if self.game.RIGHT_KEY and self.view == "setup":
            self._edit_setup_value(rows[self.selected][1], 1)
        clicked = self.clicked_button()
        if clicked is not None:
            self.selected = self._visible_offset + clicked
        if not (self.game.START_KEY or clicked is not None):
            return
        if self.view == "setup":
            self._activate_setup(rows[self.selected][1])
        else:
            self._activate_run(rows[self.selected][1])

    def display_menu(self):
        self.run_display = True
        self.game.reset_keys()
        while self.run_display and self.game.running:
            self._consume_launch_result()
            self._consume_stop_result()
            self._consume_pause_result()
            self._consume_delete_result()
            self._consume_insight_result()
            self._refresh_runs()
            self.begin_frame()
            if self.view == "about":
                self.check_input()
                if not self.run_display:
                    break
                if self.view != "about":
                    continue
                self.draw_training_about()
                self.blit_screen()
                continue
            if self.view == "dashboard":
                self.check_input()
                if not self.run_display:
                    break
                if self.view != "dashboard":
                    continue
                self.draw_training_dashboard()
                self.blit_screen()
                continue
            if self.view == "runs":
                self._check_runs_input()
                if not self.run_display:
                    break
                if self.view != "runs":
                    continue
                self.draw_training_runs()
                self.blit_screen()
                continue
            if self.view == "advanced":
                self.check_input()
                if not self.run_display:
                    break
                if self.view != "advanced":
                    continue
                self.draw_advanced_neat()
                self.blit_screen()
                continue
            self.check_input()
            if not self.run_display:
                break
            if self.view != "setup":
                continue
            self.draw_training_cockpit()
            self.blit_screen()

    def _detail_dialog(self, item):
        title = self.tr("training_run_details", title=run_title(item))
        self.show_lines(title, self.service.run_detail_lines(item, self.game.language))

    def _text_dialog(self, title, initial):
        return self.prompt_text(title, initial, max_length=32)

    def _confirm_dialog(self, title, lines):
        return self.confirm_action(title, lines, confirm_label=self.tr("training_launch"))
