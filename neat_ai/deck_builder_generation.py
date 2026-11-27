import json
import math
import random
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from time import ctime, time

import neat

from cards.power import Power
from neat_ai.ai_training_logger import AITrainingLogger, Genome, MatchDBT
from neat_ai.deck_builder import build_deck
from neat_ai.evolution_support import (
    build_matchups,
    estimate_remaining_seconds,
    evaluate_pair,
    genome_guid,
    remember_best_controller,
)
from neat_ai.player_artifacts import export_player_artifact
from neat_ai.training_telemetry import emit_training_event


def build_generation_decks(
    genomes,
    config,
    settings,
    training_id: int,
    generation: int,
    logger: AITrainingLogger,
):
    decks = {}
    genome_rows = {}

    for genome_id, genome in genomes:
        network = neat.nn.FeedForwardNetwork.create(genome, config)
        deck = build_deck(
            network,
            max_power=Power(settings.max_card_power),
            banned_card_ids=settings.banned_card_ids,
        )
        deck.name = f"Gen{generation}_ID{genome_id}"
        logger.save_training_deck(deck, training_id)
        decks[genome_id] = deck

        row = Genome(
            guid=genome_guid(training_id, generation, genome_id),
            gen=generation,
            deck_id=deck.id,
            training_id=training_id,
            score=0.0,
        )
        logger.save_genome(row)
        genome_rows[genome_id] = row
        genome.fitness = 0.0

    return decks, genome_rows


def schedule_generation_matches(
    matches,
    decks,
    settings,
    training_id: int,
    generation: int,
    logger: AITrainingLogger,
):
    scheduled = []
    match_rows = {}
    evaluator_settings = settings.evaluator_settings()

    for (first_id, _), (second_id, _) in matches:
        match_guid = f"T{training_id}:{first_id}-vs-{second_id}:gen{generation}"
        row = MatchDBT(
            guid=match_guid,
            genome_1=genome_guid(training_id, generation, first_id),
            genome_2=genome_guid(training_id, generation, second_id),
            deck_1=decks[first_id].id,
            deck_2=decks[second_id].id,
            gen=generation,
            result=None,
        )
        logger.save_match_dbt(row)
        match_rows[match_guid] = row
        scheduled.append(
            (
                first_id,
                decks[first_id],
                second_id,
                decks[second_id],
                match_guid,
                evaluator_settings,
            )
        )

    return scheduled, match_rows


def run_generation_matches(
    scheduled,
    genome_ids,
    settings,
    training_id: int,
    generation: int,
    generation_started_at: float,
    logger: AITrainingLogger,
    match_rows,
):
    scores = {genome_id: 0.0 for genome_id in genome_ids}
    match_counts = {genome_id: 0 for genome_id in genome_ids}
    best_controllers = {}

    with ProcessPoolExecutor(max_workers=settings.outer_workers) as executor:
        futures = [executor.submit(evaluate_pair, *match) for match in scheduled]
        for completed, future in enumerate(as_completed(futures), start=1):
            (
                first_id,
                first_fitness,
                first_controller,
                second_id,
                second_fitness,
                second_controller,
                match_guid,
            ) = future.result()

            if not math.isfinite(first_fitness) or not math.isfinite(second_fitness):
                raise RuntimeError(
                    f"Deck matchup {match_guid} produced non-finite fitness"
                )

            scores[first_id] += first_fitness
            scores[second_id] += second_fitness
            match_counts[first_id] += 1
            match_counts[second_id] += 1
            remember_best_controller(
                best_controllers, first_id, first_fitness, first_controller
            )
            remember_best_controller(
                best_controllers, second_id, second_fitness, second_controller
            )

            match_row = match_rows[match_guid]
            match_row.result = first_fitness
            logger.save_match_dbt(match_row)

            print(
                f"generation: {generation} | training round: "
                f"{completed}/{len(scheduled)} | time: {ctime(time())}"
            )
            emit_training_event(
                "phase_progress",
                phase="deck_evolution",
                training_id=training_id,
                generation=generation,
                total_generations=settings.outer_generations,
                completed=completed,
                total=len(scheduled),
                phase_progress=((generation - 1) + completed / len(scheduled))
                / settings.outer_generations,
                eta_seconds=estimate_remaining_seconds(
                    generation_started_at,
                    completed,
                    len(scheduled),
                    max(0, settings.outer_generations - generation),
                ),
            )

    return scores, match_counts, best_controllers


def save_generation_results(
    genomes,
    decks,
    genome_rows,
    scores,
    match_counts,
    best_controllers,
    expected_matches: int,
    settings,
    generation: int,
    artifact_root: Path,
    logger: AITrainingLogger,
):
    for genome_id, genome in genomes:
        if match_counts[genome_id] != expected_matches:
            raise RuntimeError(
                f"Genome {genome_id} played {match_counts[genome_id]} opponents; "
                f"expected {expected_matches}"
            )

        genome.fitness = scores[genome_id] / match_counts[genome_id]
        retained = best_controllers.get(genome_id)
        if retained is None:
            raise RuntimeError(f"Deck genome {genome_id} has no retained controller")

        deck = decks[genome_id]
        artifact = export_player_artifact(
            artifact_root / "trained_ai",
            retained[1],
            deck,
            mission="deck-evolution",
            role=f"deck-{deck.id}",
            run_label=settings.run_label,
            generation=settings.evaluator_generations,
            display_name=f"{deck.name} · evolution gen {generation} player",
        )
        genome_row = genome_rows[genome_id]
        genome_row.score = genome.fitness
        genome_row.pickle_path = str(artifact.path.resolve())
        logger.save_genome(genome_row)


def evaluate_builder_generation(
    genomes,
    config,
    settings,
    training_row,
    generation: int,
    species_count: int,
    metadata: dict,
    artifact_root: Path,
):
    """Build, evaluate, and record one NEAT deck-builder generation."""
    generation_started_at = time()
    population_size = len(genomes)
    metadata["observed_populations"].append(
        {
            "generation": generation,
            "population": population_size,
            "species": species_count,
        }
    )

    rng = random.Random(f"{settings.seed}:{generation}:matchups")
    matches = build_matchups(genomes, settings.max_matches_per_genome, rng)
    if not matches:
        raise RuntimeError("Builder generation has no legal matchups")

    emit_training_event(
        "phase_progress",
        phase="deck_evolution",
        training_id=training_row.id,
        generation=generation,
        total_generations=settings.outer_generations,
        completed=0,
        total=len(matches),
        phase_progress=max(0.0, (generation - 1) / settings.outer_generations),
    )

    logger = AITrainingLogger()
    decks, genome_rows = build_generation_decks(
        genomes,
        config,
        settings,
        training_row.id,
        generation,
        logger,
    )
    scheduled, match_rows = schedule_generation_matches(
        matches,
        decks,
        settings,
        training_row.id,
        generation,
        logger,
    )
    genome_ids = [genome_id for genome_id, _ in genomes]
    scores, match_counts, best_controllers = run_generation_matches(
        scheduled,
        genome_ids,
        settings,
        training_row.id,
        generation,
        generation_started_at,
        logger,
        match_rows,
    )
    save_generation_results(
        genomes,
        decks,
        genome_rows,
        scores,
        match_counts,
        best_controllers,
        expected_matches=2 * len(matches) // population_size,
        settings=settings,
        generation=generation,
        artifact_root=artifact_root,
        logger=logger,
    )

    training_row.metadata = json.dumps(metadata, sort_keys=True)
    logger.save_training(training_row)
    emit_training_event(
        "generation_completed",
        phase="deck_evolution",
        training_id=training_row.id,
        generation=generation,
        total_generations=settings.outer_generations,
        phase_progress=generation / settings.outer_generations,
        best_score=max(genome.fitness for _, genome in genomes),
    )
