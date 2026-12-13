"""Pure training-setup models used by the Pygame menu and tests."""

from __future__ import annotations

from dataclasses import dataclass

from neat_ai.config_profiles import default_values
from neat_ai.deck_evaluator import DEFAULT_DIAGNOSTIC_HOLDOUT_GENERATIONS
from neat_ai.direct_deck_evolution_algorithm import CompositionEvolutionSettings
from neat_ai.training_plan import matchup_checkpoints
from py_game.language import EnglishLanguage
from py_game.training_service import TrainingKind, TrainingRequest


@dataclass(frozen=True)
class TrainingPreset:
    key: str
    label: str
    generations: int
    workers: int
    evaluation_games: int
    outer_generations: int = 1
    matches_per_genome: int = 12
    holdout_seed_pairs: int = 20
    seed_set_index: int = 0


PLAYER_PRESETS = (
    TrainingPreset("quick", "Quick exploratory", 10, 4, 100, outer_generations=1),
    TrainingPreset("balanced", "Balanced", 40, 8, 1_000, outer_generations=5),
    TrainingPreset("deep", "Deep study", 65, 12, 2_000, outer_generations=10),
)

MATCHUP_PRESETS = (
    TrainingPreset("quick", "Quick exploratory", 10, 4, 100),
    TrainingPreset("balanced", "Balanced", 40, 8, 1_000),
    TrainingPreset("deep", "Deep study", 65, 12, 2_000),
)

BUILDER_PRESETS = (
    TrainingPreset("quick", "Quick check", 35, 4, 20, 1, 4, 5, 0),
    TrainingPreset("balanced", "Balanced", 50, 8, 100, 1, 12, 20, 0),
    TrainingPreset("deep", "Deep study", 65, 12, 300, 10, 12, 20, 2),
)


@dataclass(frozen=True)
class TrainingWorkload:
    headline: str
    details: tuple[str, ...]


def presets_for(kind: TrainingKind) -> tuple[TrainingPreset, ...]:
    if kind in {TrainingKind.PLAYER_DECK, TrainingKind.COUNTER_V2}:
        return PLAYER_PRESETS
    if kind == TrainingKind.MATCHUP_EVALUATION:
        return MATCHUP_PRESETS
    return BUILDER_PRESETS


def _population(request: TrainingRequest, profile: str) -> int:
    """NEAT pop_size of a config profile: the run's override, else the default config."""
    override = request.neat_config_overrides.get(profile, {}).get("NEAT.pop_size")
    return int(override or default_values(profile)["NEAT.pop_size"])


def training_workload(request: TrainingRequest, language=None) -> TrainingWorkload:
    """Describe scheduled work without pretending to predict wall-clock cost."""
    text = (language or EnglishLanguage()).text
    players = _population(request, "evaluator")
    decks = (
        _population(request, "builder")
        if request.kind in {TrainingKind.PLAYER_DECK, TrainingKind.DECK_BUILDER}
        else CompositionEvolutionSettings().population_size
    )
    comparison_prefix = (
        text("workload_exploratory") if request.evaluation_games < 1_000 else ""
    )
    if request.kind in {TrainingKind.PLAYER_DECK, TrainingKind.COUNTER_V2}:
        controller_games = request.evaluator_generations * players**2
        candidate_games = (
            request.outer_generations * decks * request.evaluation_games
        )
        total_games = controller_games + candidate_games
        return TrainingWorkload(
            headline=comparison_prefix + text("training_simulated_games", count=f"{total_games:,}"),
            details=(
                text(
                    "workload_counter_generations",
                    count=request.outer_generations,
                    candidates=text(
                        "workload_candidates_direct"
                        if request.kind == TrainingKind.COUNTER_V2
                        else "workload_candidates_neat",
                        count=decks,
                    ),
                ),
                text("workload_controller_generations", count=request.evaluator_generations, games=f"{controller_games:,}"),
                text("workload_validation_games", each=request.evaluation_games, total=f"{candidate_games:,}"),
                text("workload_counter_note", count=decks),
            ),
        )

    if request.kind == TrainingKind.MATCHUP_EVALUATION:
        checkpoints = matchup_checkpoints(request.evaluator_generations)
        checkpoint_games = len(checkpoints) * request.evaluation_games
        # Matchup controller learning evaluates every genome pairing from
        # both seat/player-ID perspectives using the same game seed.
        training_games = request.evaluator_generations * players**2 * 2
        total_games = training_games + checkpoint_games
        return TrainingWorkload(
            headline=comparison_prefix + text("training_simulated_games", count=f"{total_games:,}"),
            details=(
                text("workload_matchup_populations", generations=request.evaluator_generations, games=f"{training_games:,}"),
                text("workload_matchup_checkpoints", count=len(checkpoints), games=f"{checkpoint_games:,}"),
                text("workload_matchup_workers", workers=request.workers, generations=", ".join(map(str, checkpoints))),
                text("workload_matchup_note"),
            ),
        )

    pairings = len(request.seeds) * request.outer_generations * decks * request.matches_per_genome // 2
    # Per pairing: the players learn, then validation runs at each checkpoint and at the end,
    # each time on holdout_seed_pairs shuffles played from both seats.
    validations = sum(g < request.evaluator_generations for g in DEFAULT_DIAGNOSTIC_HOLDOUT_GENERATIONS) + 1
    games = request.evaluator_generations * players**2 + validations * 2 * request.holdout_seed_pairs
    return TrainingWorkload(
        headline=text("training_simulated_games", count=f"{pairings * games:,}"),
        details=(text("workload_evolution_pairings", pairings=f"{pairings:,}", games=f"{games:,}"),),
    )


def wilson_interval(wins: int, games: int, z: float = 1.96) -> tuple[float, float]:
    """Return a 95% Wilson interval for the observed win proportion."""
    if games <= 0:
        return 0.0, 0.0
    proportion = wins / games
    denominator = 1 + z * z / games
    center = (proportion + z * z / (2 * games)) / denominator
    margin = (
        z
        * ((proportion * (1 - proportion) / games + z * z / (4 * games * games)) ** 0.5)
        / denominator
    )
    return max(0.0, center - margin), min(1.0, center + margin)
