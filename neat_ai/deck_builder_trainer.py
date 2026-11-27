import datetime
import json
import os
import pickle
import random
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from time import time

import neat

from cards.power import Power
from neat_ai.ai_training_logger import AITrainingLogger, Training
from neat_ai.config_profiles import config_path
from neat_ai.deck_builder_generation import evaluate_builder_generation
from neat_ai.deck_evaluator import (
    DEFAULT_CROSSPLAY_REFERENCE_GENERATION,
    DEFAULT_DIAGNOSTIC_HOLDOUT_GENERATIONS,
    DEFAULT_EVALUATOR_GENERATIONS,
    EvaluatorSettings,
)
from neat_ai.training_metadata import database_hashes, git_metadata
from neat_ai.training_runtime import (
    TrainingPauseRequested,
    ensure_training_disk_space,
    pause_requested,
)
from neat_ai.training_telemetry import emit_training_event


DEFAULT_RUN_LABEL = "deck-builder-evolution"
DEFAULT_RUN_DESCRIPTION = (
    "Evolve a NEAT deck-building network by evaluating its generated decks "
    "against other decks in the same population."
)
DEFAULT_OUTER_GENERATIONS = 10


@dataclass(frozen=True)
class BuilderSettings:
    seed: int
    run_label: str = DEFAULT_RUN_LABEL
    description: str = DEFAULT_RUN_DESCRIPTION
    outer_generations: int = DEFAULT_OUTER_GENERATIONS
    max_matches_per_genome: int = 12
    outer_workers: int = 2
    evaluator_generations: int = DEFAULT_EVALUATOR_GENERATIONS
    evaluator_workers: int = 12
    holdout_seed_pairs: int = 20
    early_holdout_generation: int = 5
    diagnostic_holdout_generations: tuple[int, ...] = (
        DEFAULT_DIAGNOSTIC_HOLDOUT_GENERATIONS
    )
    crossplay_reference_generation: int | None = (
        DEFAULT_CROSSPLAY_REFERENCE_GENERATION
    )
    log_training_games: bool = False
    checkpoint_path: str | None = None
    resume_training_id: int | None = None
    max_card_power: int = Power.LEGENDARY.value
    banned_card_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if self.outer_generations < 1:
            raise ValueError("Outer generations must be positive")
        if self.max_matches_per_genome < 1:
            raise ValueError("Matches per genome must be positive")
        if self.max_matches_per_genome % 2:
            raise ValueError("Matches per genome must be even for seat balance")
        if self.outer_workers < 1:
            raise ValueError("Outer workers must be positive")
        Power(self.max_card_power)
        self.evaluator_settings()

    def evaluator_settings(self) -> EvaluatorSettings:
        return EvaluatorSettings(
            generations=self.evaluator_generations,
            workers=self.evaluator_workers,
            holdout_seed_pairs=self.holdout_seed_pairs,
            early_holdout_generation=self.early_holdout_generation,
            diagnostic_holdout_generations=self.diagnostic_holdout_generations,
            crossplay_reference_generation=self.crossplay_reference_generation,
            seed=self.seed,
            log_training_games=self.log_training_games,
        )


def checkpoint_completed_generation(path: str | Path) -> int:
    match = re.search(r"gen-(\d+)$", str(path))
    if match is None:
        raise ValueError("Checkpoint filename does not contain its generation")
    return int(match.group(1)) + 1


def _training_metadata(
    project_root: Path,
    builder_config: str,
    evaluator_config: str,
    settings: BuilderSettings,
) -> dict:
    return {
        "schema_version": 3,
        "description": settings.description,
        "settings": asdict(settings),
        "builder_config": builder_config,
        "evaluator_config": evaluator_config,
        "git": git_metadata(project_root),
        "database_hashes": database_hashes(project_root),
        "observed_populations": [],
        "termination_reason": None,
    }


def _open_training_run(
    logger: AITrainingLogger,
    settings: BuilderSettings,
    project_root: Path,
    builder_config: str,
    evaluator_config: str,
    completed_generations: int,
):
    if settings.resume_training_id is None:
        metadata = _training_metadata(
            project_root,
            builder_config,
            evaluator_config,
            settings,
        )
        training_row = Training(
            start_date=str(datetime.datetime.now()),
            config=builder_config,
            metadata=json.dumps(metadata, sort_keys=True),
            description=settings.description,
        )
        return logger.save_training(training_row), metadata

    training_row = logger.get_training(settings.resume_training_id)
    if training_row is None:
        raise ValueError(f"Training run {settings.resume_training_id} no longer exists")
    try:
        metadata = json.loads(training_row.metadata or "{}")
    except (TypeError, json.JSONDecodeError):
        metadata = {}
    if not isinstance(metadata, dict):
        metadata = {}

    metadata.setdefault("observed_populations", [])
    metadata["settings"] = asdict(settings)
    metadata["termination_reason"] = None
    metadata["resumed_from_generation"] = completed_generations
    training_row.end_date = None
    training_row.config = builder_config
    training_row.metadata = json.dumps(metadata, sort_keys=True)
    training_row.description = settings.description
    logger.save_training(training_row)
    return training_row, metadata


def train_deck_builder(settings: BuilderSettings):
    project_root = Path(__file__).resolve().parents[1]
    ensure_training_disk_space(project_root)

    artifact_root = Path(
        os.environ.get("TRAINING_ARTIFACT_DIR", Path(__file__).resolve().parent)
    )
    builder_config_path = config_path("builder")
    evaluator_config_path = config_path("evaluator")
    builder_config = builder_config_path.read_text()
    evaluator_config = evaluator_config_path.read_text()
    neat_config = neat.Config(
        neat.DefaultGenome,
        neat.DefaultReproduction,
        neat.DefaultSpeciesSet,
        neat.DefaultStagnation,
        str(builder_config_path),
    )

    random.seed(settings.seed)
    completed_generations = 0
    if settings.checkpoint_path:
        population = neat.Checkpointer.restore_checkpoint(settings.checkpoint_path)
        completed_generations = checkpoint_completed_generation(
            settings.checkpoint_path
        )
        if completed_generations >= settings.outer_generations:
            raise ValueError("Checkpoint already reached the requested generation count")
        population.generation = completed_generations
    else:
        population = neat.Population(neat_config)

    logger = AITrainingLogger()
    training_row, metadata = _open_training_run(
        logger,
        settings,
        project_root,
        builder_config,
        evaluator_config,
        completed_generations,
    )
    print(f"training id: {training_row.id} | seed: {settings.seed}")
    emit_training_event(
        "run_resumed" if settings.checkpoint_path else "run_started",
        phase="deck_evolution",
        training_id=training_row.id,
        generation=completed_generations,
        total_generations=settings.outer_generations,
        phase_progress=completed_generations / settings.outer_generations,
        seed=settings.seed,
    )

    checkpoint_dir = artifact_root / "checkpoints" / "deck_builder_trainer"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    checkpoint_prefix = checkpoint_dir / (
        f"training_{training_row.id}_seed_{settings.seed}_gen-"
    )
    population.add_reporter(
        neat.Checkpointer(generation_interval=1, filename_prefix=str(checkpoint_prefix))
    )

    generation = completed_generations
    started_at = time()

    def evaluate_generation(genomes, config):
        nonlocal generation
        generation += 1
        evaluate_builder_generation(
            genomes,
            config,
            settings,
            training_row,
            generation,
            len(population.species.species),
            metadata,
            artifact_root,
        )

    try:
        winner = population.run(
            evaluate_generation,
            settings.outer_generations - completed_generations,
        )
        metadata["termination_reason"] = "completed"
    except BaseException as error:
        if pause_requested():
            paused_generation = max(completed_generations, generation - 1)
            metadata["termination_reason"] = "paused"
            metadata["paused_after_generation"] = paused_generation
            training_row.end_date = None
            training_row.metadata = json.dumps(metadata, sort_keys=True)
            logger.save_training(training_row)
            emit_training_event(
                "run_paused",
                phase="paused",
                training_id=training_row.id,
                generation=paused_generation,
                total_generations=settings.outer_generations,
                elapsed_seconds=time() - started_at,
            )
            raise TrainingPauseRequested() from None

        metadata["termination_reason"] = f"failed: {type(error).__name__}: {error}"
        training_row.end_date = str(datetime.datetime.now())
        training_row.metadata = json.dumps(metadata, sort_keys=True)
        logger.save_training(training_row)
        emit_training_event(
            "run_failed",
            phase="failed",
            training_id=training_row.id,
            error=f"{type(error).__name__}: {error}",
            elapsed_seconds=time() - started_at,
        )
        raise

    training_row.end_date = str(datetime.datetime.now())
    training_row.metadata = json.dumps(metadata, sort_keys=True)
    logger.save_training(training_row)

    output_dir = artifact_root / "trained_ai"
    output_dir.mkdir(parents=True, exist_ok=True)
    winner_path = output_dir / (
        f"best_builder_training_{training_row.id}_seed_{settings.seed}_"
        f"gen_{generation}.pickle"
    )
    with winner_path.open("wb") as winner_file:
        pickle.dump(winner, winner_file)

    elapsed_hours = (time() - started_at) / 3600
    print(f"best fitness: {winner.fitness}")
    print(f"training time: {elapsed_hours:.2f} hours")
    print(f"winner: {winner_path}")
    emit_training_event(
        "run_completed",
        phase="completed",
        training_id=training_row.id,
        generation=generation,
        total_generations=settings.outer_generations,
        phase_progress=1.0,
        elapsed_seconds=time() - started_at,
        best_score=winner.fitness,
        artifact_path=str(winner_path),
    )
    return winner


if __name__ == "__main__":
    from neat_ai.cli.deck_builder_training import main

    main()
