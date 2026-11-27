import argparse

from neat_ai.deck_builder_trainer import (
    DEFAULT_OUTER_GENERATIONS,
    DEFAULT_RUN_DESCRIPTION,
    DEFAULT_RUN_LABEL,
    BuilderSettings,
    train_deck_builder,
)
from neat_ai.deck_evaluator import (
    DEFAULT_CROSSPLAY_REFERENCE_GENERATION,
    DEFAULT_DIAGNOSTIC_HOLDOUT_GENERATIONS,
    DEFAULT_EVALUATOR_GENERATIONS,
)
from neat_ai.training_runtime import TrainingPauseRequested


DEFAULT_SEEDS = (667615478, 2069633686, 915632071, 274633778)


def parse_args():
    parser = argparse.ArgumentParser(description="Evolve a NEAT deck builder")
    parser.add_argument("--seeds", type=int, nargs="+", default=list(DEFAULT_SEEDS))
    parser.add_argument("--run-label", default=DEFAULT_RUN_LABEL)
    parser.add_argument("--description", default=DEFAULT_RUN_DESCRIPTION)
    parser.add_argument(
        "--outer-generations",
        type=int,
        default=DEFAULT_OUTER_GENERATIONS,
    )
    parser.add_argument("--max-matches-per-genome", type=int, default=12)
    parser.add_argument("--outer-workers", type=int, default=2)
    parser.add_argument(
        "--evaluator-generations",
        type=int,
        default=DEFAULT_EVALUATOR_GENERATIONS,
    )
    parser.add_argument("--evaluator-workers", type=int, default=12)
    parser.add_argument("--holdout-seed-pairs", type=int, default=20)
    parser.add_argument("--early-holdout-generation", type=int, default=5)
    parser.add_argument(
        "--diagnostic-holdout-generations",
        type=int,
        nargs="+",
        default=list(DEFAULT_DIAGNOSTIC_HOLDOUT_GENERATIONS),
    )
    parser.add_argument(
        "--crossplay-reference-generation",
        type=int,
        default=DEFAULT_CROSSPLAY_REFERENCE_GENERATION,
    )
    parser.add_argument("--log-training-games", action="store_true")
    parser.add_argument("--checkpoint")
    parser.add_argument("--resume-training-id", type=int)
    parser.add_argument("--resume-seed", type=int)
    parser.add_argument("--max-card-power", type=int, choices=range(3), default=2)
    parser.add_argument("--banned-card-id", action="append", default=[])
    return parser.parse_args()


def main() -> None:
    arguments = parse_args()
    run_seeds = list(arguments.seeds)

    if arguments.checkpoint:
        if arguments.resume_seed is None:
            if len(run_seeds) != 1:
                raise SystemExit(
                    "--checkpoint with multiple seeds requires --resume-seed"
                )
            arguments.resume_seed = run_seeds[0]
        if arguments.resume_seed not in run_seeds:
            raise SystemExit("--resume-seed must be present in --seeds")
        run_seeds = run_seeds[run_seeds.index(arguments.resume_seed):]

    try:
        for index, run_seed in enumerate(run_seeds):
            train_deck_builder(
                BuilderSettings(
                    seed=run_seed,
                    run_label=arguments.run_label,
                    description=arguments.description,
                    outer_generations=arguments.outer_generations,
                    max_matches_per_genome=arguments.max_matches_per_genome,
                    outer_workers=arguments.outer_workers,
                    evaluator_generations=arguments.evaluator_generations,
                    evaluator_workers=arguments.evaluator_workers,
                    holdout_seed_pairs=arguments.holdout_seed_pairs,
                    early_holdout_generation=arguments.early_holdout_generation,
                    diagnostic_holdout_generations=tuple(
                        arguments.diagnostic_holdout_generations
                    ),
                    crossplay_reference_generation=(
                        arguments.crossplay_reference_generation
                    ),
                    log_training_games=arguments.log_training_games,
                    checkpoint_path=arguments.checkpoint if index == 0 else None,
                    resume_training_id=(
                        arguments.resume_training_id if index == 0 else None
                    ),
                    max_card_power=arguments.max_card_power,
                    banned_card_ids=tuple(arguments.banned_card_id),
                )
            )
    except TrainingPauseRequested:
        raise SystemExit(75) from None


if __name__ == "__main__":
    main()
