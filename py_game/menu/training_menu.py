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
    ABOUT_PAGES = (
        (
            "Evolve counter v1",
            "The original NEAT deck builder searches for counters",
            (
                ("Training type", "Choose Evolve deck v1 for the historical NEAT builder or Evolve counter v2 for direct composition evolution."),
                ("Outer optimizer", "A NEAT deck-builder network constructs every counter candidate card by card."),
                ("Run label", "Defaults to mission_preset_YYMMDD-HH_deck_run-ID and remains editable."),
                ("Deck", "Your selected deck stays fixed while a population evolves decks designed to counter it."),
                ("Counter generations", "How many generations of counter-deck candidates survive, mutate, and improve."),
                ("Controller generations", "Both sides keep the same evolving controller populations across every counter generation; progress is not reset between opponents."),
                ("Games per counter", "Use at least 1,000 seat-balanced games for a comparison run. Smaller diagnostics remain exploratory."),
                ("Card pool", "Maximum card level excludes every stronger card; banned cards are removed from all generated counter decks."),
                ("Results", "Overall deck win rate aggregates the final counter population; Top counter is the opponent deck with the highest win rate against your deck."),
            ),
        ),
        (
            "Evolve counter v2",
            "Evolve legal counter-deck compositions directly",
            (
                ("Outer optimizer", "Direct card mutation, crossover, elitism, tournament selection, and random injection replace the NEAT deck builder."),
                ("Deck", "Your selected deck remains fixed; only the opposing deck population evolves."),
                ("Persistent players", "The same subject and counter controller populations continue learning across every counter generation."),
                ("Composition safety", "Every candidate is a unique legal 10-12 card multiset that respects normal and legendary copy limits."),
                ("Card pool", "Maximum card level and the paginated banned-card selector constrain initialization, crossover, and mutation."),
                ("Games per counter", "Use at least 1,000 seat-balanced games for comparison; smaller samples remain exploratory."),
                ("Advanced configuration", "V2 uses NEAT only for controller/evaluator learning, so no deck-builder NEAT tab is shown."),
            ),
        ),
        (
            "Matchup evaluation",
            "Coevolve players for two fixed decks",
            (
                ("Deck A and Deck B", "The two fixed decks whose controllers learn directly against each other."),
                ("Controller generations", "Both player populations evolve together; checkpoint results show how the matchup changes as play improves."),
                ("Games per checkpoint", "Use at least 1,000 seat-balanced holdout games for comparison; smaller checkpoints remain exploratory."),
                ("What it answers", "Use this when you want a direct deck-vs-deck win-rate curve rather than new deck construction."),
                ("Workers", "Parallel match processes; 4 is gentle, 8 balanced, and 12 suits a capable machine."),
            ),
        ),
        (
            "Deck evolution v1",
            "The original NEAT network learns how to construct candidate decks",
            (
                ("Outer optimizer", "A NEAT deck-builder network chooses cards sequentially. Its network genome is selected through the fitness of the deck it constructs."),
                ("Best use", "Keep v1 for historical comparison and experiments about reusable deck-building policies."),
                ("Tradeoff", "Network mutations affect deck construction indirectly and equivalent compositions may be represented by different builder genomes."),
                ("Advanced groups", "V1 exposes separate Deck builder and Controller / evaluator NEAT configurations."),
                ("Card pool", "Maximum card level and banned cards constrain every deck emitted by the NEAT builder."),
            ),
        ),
        (
            "Deck evolution v2",
            "Evolve a broad population of deck compositions without one fixed target",
            (
                ("Seeds", "One seed iterates quickly; four seeds give stronger, more reproducible evidence."),
                ("Outer generations", "Direct composition-evolution cycles; use 1 while tuning and 10 for an initial study."),
                ("Inner generations", "Controller training per candidate deck; 50 is the recommended balance."),
                ("Rival decks per generation", "How many distinct evolved decks each composition faces. More rivals reduce schedule luck but cost more; the value must be even so seats stay balanced."),
                ("Evaluator workers", "Parallel inner matches; choose 8 normally or 12 with ample CPU and RAM."),
                ("Validation seed pairs", "Unseen seat-balanced checks against overfitting; keep 20 for reported results."),
                ("Evolution v2", "Decks are now evolved directly with legal card mutation, crossover, elitism, and strict composition uniqueness. NEAT is used only to train players."),
                ("Card pool", "Maximum card level and banned cards constrain the initial population and every later mutation or crossover."),
                ("Pause and resume", "After the first outer generation, pause rolls back unfinished work to the latest checkpoint. Resume works after closing the game or restarting the OS."),
            ),
        ),
        (
            "Recommended missions",
            "Choose the cost and confidence level you actually need",
            (
                ("Quick smoke test", "10 player generations, 4 workers, 100 evaluation games; exploratory pipeline check."),
                ("Balanced counter lab", "5 counter generations, 40 persistent controller generations, and 1,000 games per candidate."),
                ("Balanced matchup", "40 generations, 8 workers, and 1,000 seat-balanced games per checkpoint."),
                ("Deck-builder rehearsal", "1 outer generation, 50 inner, 12 matches, one seed; catch setup issues."),
                ("Final deck study", "10 outer, 65 inner, 12 matches, four seeds, 20 holdouts; expect a long run."),
                ("Arena sections", "Overview shows live operation; Learning, Evaluation, and Conclusions explain results."),
            ),
        ),
        (
            "NEAT config",
            "Tune evolution only when the mission-level controls are not enough",
            (
                ("Configuration groups", "Deck evolution v1 exposes deck-builder and controller/evaluator networks. Evolve counter v2, Deck evolution v2, and matchup evaluation use NEAT only for controller/evaluator training."),
                ("Pagination", "Each page contains eight parameters. Switch network groups with the tabs and pages with Left/Right or the page buttons."),
                ("Named configurations", "Save a complete mission-specific setup under a name and load it into future runs. Applying a named setup does not alter the project defaults."),
                ("Private job copies", "Every run receives its own validated config files in the run artifact directory, so later edits cannot change an active or historical run."),
                ("Locked dimensions", "Input and output counts are visible but locked because the game-state encoder and legal-action decoder require exact dimensions."),
                ("Safe experimentation", "Change one family of parameters at a time, save a baseline, and compare multiple seeded runs before drawing conclusions."),
            ),
        ),
    )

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
        self.cockpit = TrainingCockpitState(self.deck_ids, self.training_cards)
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
        }.get(str(status).lower(), str(status))

    def _localized_telemetry_text(self, value):
        text = str(value)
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
                self.message = f"Could not refresh runs: {result[1]}"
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
            self.message = "Training launch is already in progress"
            self.message_color = self.game.palette.accent
            return
        validation = self.cockpit.validate()
        if validation.request is None:
            self.message = next(iter(validation.errors.values()), "Fix the highlighted settings")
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
            self.message = str(error)
            self.message_color = self.game.palette.danger
            return
        self.setup_review_open = True
        self.setup_review_selected = 0

    def _start_training(self, request):
        if self._launch_thread is not None and self._launch_thread.is_alive():
            self.message = "Training launch is already in progress"
            self.message_color = self.game.palette.accent
            return
        try:
            request.validate()
        except ValueError as error:
            self.setup_review_open = False
            self.message = str(error)
            self.message_color = self.game.palette.danger
            return
        self.message = "Starting training…"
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
            self.message = value
            self.message_color = self.game.palette.danger
            return
        self.setup_review_open = False
        self.setup_review_request = None
        self.message = f"Started {value.job_id}"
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
            "Stop this training run?",
            (
                job.job_id,
                "The UI-owned trainer process will be stopped.",
                "Completed artifacts and logs will remain on disk.",
            ),
            confirm_label="Stop training",
        ):
            return
        self.message = "Stopping training safely…"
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
            self.message = f"Could not stop training: {value}"
            self.message_color = self.game.palette.danger
            return
        if value is None:
            self.message = "Training had already finished"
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
        self.message = "Training stopped; artifacts and logs were kept"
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
            self.message = "Stop this training run before deleting it"
            self.message_color = self.game.palette.danger
            return
        label = self._run_library_label(item)
        if not self.confirm_action(
            "Delete this training run?",
            (
                label,
                "Stored training evidence, logs, and UI artifacts will be deleted.",
                "Decks already adopted into My decks will be preserved.",
            ),
            confirm_label="Delete run",
        ):
            return
        self.message = "Deleting training run…"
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
            self.message = f"Could not delete training run: {value}"
            self.message_color = self.game.palette.danger
            return
        if self.dashboard_item is item:
            self.dashboard_item = None
            self.view = "runs"
        self.run_selected = max(0, self.run_selected - 1)
        self.message = "Training run deleted"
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
                self.message = (
                    "Deck Evolution resumed from outer generation "
                    f"{item.paused_generation}"
                )
                self.message_color = self.game.palette.accent
                self.dashboard_telemetry = None
                self._refresh_runs(force=True)
                return
        except (OSError, RuntimeError) as error:
            self.message = f"Could not resume training: {error}"
            self.message_color = self.game.palette.danger
            return
        checkpoint = self.service.pause_checkpoint(item)
        if not self.service.can_pause(item) or checkpoint is None:
            return
        generation, seed = checkpoint
        if not self.confirm_action(
            "Pause Deck Evolution?",
            (
                f"Resume will start from outer generation {generation} (seed {seed}).",
                "All unfinished work after that checkpoint will be discarded.",
                "The checkpoint remains resumable after an OS restart.",
            ),
            confirm_label="Pause at checkpoint",
        ):
            return
        self.message = "Pausing at the latest outer-generation checkpoint…"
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
            self.message = f"Could not pause training: {value}"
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
        self.message = (
            "Training paused at outer generation "
            f"{value.paused_generation}; later work was discarded"
        )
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
        lines = self.service.run_detail_lines(item)
        if getattr(self.game.language, "code", "en") == "cs":
            prefixes = {
                "Run ID:": "ID běhu:",
                "Training ID:": "ID trénování:",
                "Label:": "Název:",
                "Mission:": "Úloha:",
                "Status:": "Stav:",
                "Depth:": "Hloubka:",
                "Progress:": "Postup:",
                "Seeds:": "Seedy:",
                "Workers:": "Pracovní procesy:",
                "Rival decks per generation:": "Soupeřící balíčky na generaci:",
                "Checkpoint:": "Kontrolní bod:",
                "Process:": "Proces:",
            }
            localized = []
            for line in lines:
                text = str(line)
                for source, target in prefixes.items():
                    if text.startswith(source):
                        text = target + text[len(source):]
                        break
                for source in ("failed", "paused", "completed", "running", "cancelled"):
                    text = text.replace(source, self._status_display_label(source))
                localized.append(text)
            lines = localized
        self.show_lines(title, lines)

    def _text_dialog(self, title, initial):
        return self.prompt_text(title, initial, max_length=32)

    def _confirm_dialog(self, title, lines):
        return self.confirm_action(title, lines, confirm_label="Launch")
