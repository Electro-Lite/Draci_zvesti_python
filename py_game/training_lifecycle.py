"""Pure lifecycle rules for the Training Arena.

Keeping this decision table outside Pygame makes it difficult for a visual
screen to accidentally expose partial analytical results.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from py_game.language import EnglishLanguage


ACTIVE_STATUSES = frozenset(
    {"pending", "running", "pausing", "paused", "stopping"}
)
TERMINAL_NO_RESULT_STATUSES = frozenset(
    {"failed", "stopped", "cancelled", "interrupted", "incomplete"}
)
PARTIAL_RESULT_STATUSES = frozenset(
    {"paused", "failed", "stopped", "cancelled", "interrupted"}
)


class ArenaDestination(str, Enum):
    PROGRESS = "progress"
    COMPLETION_HANDOFF = "completion_handoff"
    RESULTS = "results"
    TERMINAL = "terminal"


@dataclass(frozen=True)
class ResultArtifactStatus:
    ready: bool
    state: str
    message: str

    @classmethod
    def waiting(cls, message: str = "Preparing results…"):
        return cls(False, "preparing", message)

    @classmethod
    def available(cls, message: str = "Result artifact verified"):
        return cls(True, "ready", message)

    @classmethod
    def partial(cls, message: str = "Usable partial evidence verified"):
        return cls(True, "partial", message)

    @classmethod
    def invalid(cls, message: str):
        return cls(False, "invalid", message)


def arena_destination(
    status: str,
    *,
    watched_live: bool,
    results_opened: bool,
    artifact: ResultArtifactStatus | None,
) -> ArenaDestination:
    """Return the only legal Arena destination for the current run state."""
    normalized = str(status or "pending").lower()
    if normalized == "paused":
        if artifact is not None and artifact.ready and results_opened:
            return ArenaDestination.RESULTS
        return ArenaDestination.PROGRESS
    if normalized in ACTIVE_STATUSES:
        return ArenaDestination.PROGRESS
    if normalized in PARTIAL_RESULT_STATUSES:
        if artifact is not None and artifact.ready and results_opened:
            return ArenaDestination.RESULTS
        return ArenaDestination.TERMINAL
    if normalized != "completed":
        return ArenaDestination.TERMINAL
    if artifact is None or not artifact.ready:
        return ArenaDestination.COMPLETION_HANDOFF
    if watched_live and not results_opened:
        return ArenaDestination.COMPLETION_HANDOFF
    return ArenaDestination.RESULTS


def overall_progress(telemetry) -> float | None:
    """Calculate progress only from counters explicitly emitted by a trainer."""
    status = str(getattr(telemetry, "status", "")).lower()
    if status == "completed":
        return 1.0
    phase_progress = getattr(telemetry, "phase_progress", None)
    if phase_progress is not None:
        # The last generation can finish before summaries and model artifacts
        # are flushed. Only authoritative process completion may display 100%.
        return max(0.0, min(0.99, float(phase_progress)))
    generation = int(getattr(telemetry, "generation", 0) or 0)
    total = int(getattr(telemetry, "total_generations", 0) or 0)
    if total <= 0 or generation <= 0:
        return None
    # Generation is the currently active unit.  Without a reported nested
    # fraction, only preceding generations are known complete.
    return max(0.0, min(1.0, (generation - 1) / total))


def eta_label(telemetry, duration_formatter, language=None) -> str:
    """Present a trainer ETA only while its telemetry is fresh enough."""
    words = (language or EnglishLanguage()).text
    eta = getattr(telemetry, "eta_seconds", None)
    age = getattr(telemetry, "telemetry_age_seconds", None)
    if eta is None or (age is not None and age > 120):
        return words("training_eta_estimating")
    return words("training_eta_about", duration=duration_formatter(max(0.0, float(eta))))


def mission_result_label(kind: str) -> str:
    return {
        "player_deck": "Counter NEAT results",
        "Counter-deck training": "Counter NEAT results",
        "Counter-deck evolution v2": "Counter SDE results",
        "matchup_evaluation": "Duel results",
        "Deck matchup evaluation": "Duel results",
        "deck_builder": "Evolution NEAT results",
        "Deck builder experiment": "Evolution NEAT results",
        "deck_pool_v2": "Evolution SDE results",
        "Deck pool evolution v2": "Evolution SDE results",
    }.get(str(kind), "results")


def mission_progress_name(kind: str) -> str:
    return {
        "player_deck": "Counter finding",
        "Counter-deck training": "Counter evolution NEAT",
        "Counter-deck evolution v2": "Counter evolution SDE",
        "matchup_evaluation": "Matchup evaluation",
        "Deck matchup evaluation": "Matchup evaluation",
        "deck_builder": "Deck evolution NEAT",
        "Deck builder experiment": "Deck evolution NEAT",
        "deck_pool_v2": "Deck evolution SDE",
        "Deck pool evolution v2": "Deck evolution SDE",
    }.get(str(kind), "AI training")


def progress_levels(kind: str, telemetry, language=None) -> tuple[tuple[str, str, float | None], ...]:
    """Describe only hierarchy levels represented by current telemetry."""
    words = (language or EnglishLanguage()).text
    generation = int(getattr(telemetry, "generation", 0) or 0)
    total_generations = int(getattr(telemetry, "total_generations", 0) or 0)
    completed = int(getattr(telemetry, "round_completed", 0) or 0)
    total = int(getattr(telemetry, "round_total", 0) or 0)
    phase = str(getattr(telemetry, "phase", "") or "")
    kind = {
        "Counter-deck training": "player_deck",
        "Counter-deck evolution v2": "player_deck",
        "Deck matchup evaluation": "matchup_evaluation",
        "Deck builder experiment": "deck_builder",
        "Deck pool evolution v2": "deck_builder",
    }.get(str(kind), str(kind))
    rows = []
    if total_generations:
        label = {
            "player_deck": words("training_counter_generations"),
            "matchup_evaluation": words("training_controller_generations"),
            "deck_builder": words("training_outer_generations"),
        }.get(str(kind), words("training_generations"))
        rows.append(
            (
                label,
                f"{generation} / {total_generations}",
                overall_progress(telemetry),
            )
        )
    if total:
        if kind == "deck_builder":
            label, unit = words("training_pairing_queue"), "pairings"
        elif kind == "player_deck" and phase == "counter_controller_training":
            label, unit = words("progress_persistent_training"), "generations"
        elif kind == "player_deck":
            label, unit = words("progress_candidate_validation"), "games"
        elif kind == "matchup_evaluation" and "checkpoint" in phase:
            label, unit = words("progress_checkpoint_evaluation"), "games"
        else:
            label, unit = words("progress_reported_work"), "units"
        rows.append(
            (
                label,
                words("progress_value", done=f"{completed:,}", total=f"{total:,}", unit=words(f"progress_unit_{unit}")),
                completed / total if total else None,
            )
        )
    elif kind == "deck_builder" and phase == "deck_evolution":
        rows.append(
            (
                words("progress_nested_learning"),
                words("progress_count_unavailable"),
                None,
            )
        )
    return tuple(rows)
