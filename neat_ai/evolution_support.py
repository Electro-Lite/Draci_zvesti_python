import random
from time import time

from neat_ai.deck_evaluator import EvaluatorSettings, train_deck


def genome_guid(training_id: int, generation: int, genome_id: int) -> str:
    return f"{training_id}-gen{generation}-{genome_id}"


def build_matchups(genomes, max_matches_per_genome: int, rng: random.Random):
    """Build a regular, seat-balanced set of population matchups."""
    population = list(genomes)
    size = len(population)
    if size < 2:
        return []

    opponent_count = min(max_matches_per_genome, size - 1)
    if (size * opponent_count) % 2:
        opponent_count -= 1
    if opponent_count <= 0:
        return []

    shuffled = population[:]
    rng.shuffle(shuffled)
    matches = []
    for index in range(size):
        for offset in range(1, opponent_count // 2 + 1):
            opponent = (index + offset) % size
            matches.append((shuffled[index], shuffled[opponent]))

        if opponent_count % 2:
            opponent = (index + size // 2) % size
            if index < size // 2:
                matches.append((shuffled[index], shuffled[opponent]))
    return matches


def evaluate_pair(
    first_id,
    first_deck,
    second_id,
    second_deck,
    match_guid: str,
    evaluator_settings: EvaluatorSettings,
):
    """Train controllers for one deck pairing in a worker process."""
    controllers = []

    def capture_controllers(first, second):
        controllers.extend((first, second))

    first_fitness, second_fitness = train_deck(
        first_deck,
        second_deck,
        match_guid,
        settings=evaluator_settings,
        controller_callback=capture_controllers,
    )
    if len(controllers) != 2:
        raise RuntimeError(f"Deck matchup {match_guid} produced no player controllers")
    return (
        first_id,
        first_fitness,
        controllers[0],
        second_id,
        second_fitness,
        controllers[1],
        match_guid,
    )


def remember_best_controller(storage, genome_id, score, controller) -> None:
    current = storage.get(genome_id)
    if current is None or score > current[0]:
        storage[genome_id] = (score, controller)


def estimate_remaining_seconds(
    started_at: float,
    completed: int,
    total: int,
    remaining_generations: int,
) -> float:
    """Estimate remaining work from progress in the current generation."""
    elapsed = time() - started_at
    progress = completed / total
    remaining_current = (
        elapsed * (1.0 - progress) / progress if progress >= 0.05 else 0.0
    )
    return remaining_current + elapsed * remaining_generations
