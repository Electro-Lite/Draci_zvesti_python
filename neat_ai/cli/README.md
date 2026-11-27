# `neat_ai` command-line runs

Run these commands from the project root. Using the project virtual environment
ensures that the same dependencies and Python version are used as the game UI:

```bash
cd /home/electro/Personal/UPOL/Draci_zvesti_merged
.zvesti_venv/bin/python -m neat_ai.cli.deck_builder_training --help
```

All generation counts are total requested counts. When resuming a run, do not
add the completed generations to the value passed on the command line.

## Deck evolution v1 — NEAT deck builder

This evolves a NEAT network that constructs decks card by card. Every generated
deck is evaluated by training controllers against other decks in its outer
population.

```bash
.zvesti_venv/bin/python -m neat_ai.cli.deck_builder_training \
  --seeds 104729 \
  --outer-generations 10 \
  --max-matches-per-genome 12 \
  --outer-workers 2 \
  --evaluator-generations 40 \
  --evaluator-workers 8 \
  --run-label "deck-evolution-v1-test"
```

`--max-matches-per-genome` must be even because matchups are seat-balanced.

## Deck evolution v2 — direct deck composition

This evolves card lists directly instead of evolving a deck-building network.
The inner controller evaluation is otherwise equivalent to v1.

```bash
.zvesti_venv/bin/python -m neat_ai.deck_pool_evolution_v2 \
  --seeds 104729 \
  --outer-generations 10 \
  --population-size 20 \
  --elite-count 2 \
  --tournament-size 3 \
  --max-matches-per-genome 12 \
  --outer-workers 2 \
  --evaluator-generations 40 \
  --evaluator-workers 8 \
  --run-label "deck-evolution-v2-test"
```

The v2-specific evolution controls are:

- `--crossover-rate` — probability of producing a child through crossover.
- `--mutation-rate` — probability of mutating a child.
- `--random-injection-rate` — fraction of new random decks added for diversity.
- `--elite-count` — strongest decks copied unchanged to the next generation.
- `--tournament-size` — number of candidates considered during parent selection.

## Evolve counter v1

This uses the historical NEAT deck builder to evolve counter decks against one
fixed deck. `DECK_ID` is the ID stored in `data/decks.db`.

```bash
.zvesti_venv/bin/python -m neat_ai.counter_deck_trainer DECK_ID \
  --counter-generations 5 \
  --controller-generations 40 \
  --workers 8 \
  --evaluation-games 1000 \
  --seed 104729 \
  --run-label "counter-v1-test"
```

`neat_ai.player_trainer` is retained as a compatibility alias for this command.

## Evolve counter v2

This evolves counter-deck compositions directly:

```bash
.zvesti_venv/bin/python -m neat_ai.counter_deck_trainer_v2 DECK_ID \
  --counter-generations 5 \
  --controller-generations 40 \
  --workers 8 \
  --evaluation-games 1000 \
  --seed 104729 \
  --run-label "counter-v2-test"
```

## Evaluate a fixed matchup

This coevolves controllers for two existing decks and then evaluates their
seat-balanced matchup:

```bash
.zvesti_venv/bin/python -m neat_ai.matchup_trainer DECK_ID_A DECK_ID_B \
  --generations 40 \
  --workers 8 \
  --evaluation-games 1000 \
  --seed 104729 \
  --run-label "matchup-test"
```

`neat_ai.deck_evaluator` is a lower-level diagnostic command for evaluating two
decks without the run-summary workflow:

```bash
.zvesti_venv/bin/python -m neat_ai.deck_evaluator DECK_ID_A DECK_ID_B \
  --generations 40 \
  --workers 8 \
  --seed 104729
```

## Card restrictions

All deck-evolution and counter-evolution commands accept these options:

```text
--max-card-power 0|1|2
--banned-card-id CARD_ID
```

Power values are:

| Value | Maximum permitted power |
|---:|---|
| `0` | Starter |
| `1` | Normal |
| `2` | Legendary |

Repeat `--banned-card-id` to ban multiple cards:

```bash
--max-card-power 1 \
--banned-card-id CARD_ID_A \
--banned-card-id CARD_ID_B
```

## Seeds and reproducibility

Deck evolution accepts one or more seeds. Each seed is a complete independent
training run, executed in the order provided:

```bash
--seeds 104729 104759 104761
```

Counter and matchup commands accept one `--seed`. Keeping the seed, databases,
configuration, and source revision unchanged makes failures and comparisons
reproducible.

## Checkpoints and resuming deck evolution

Deck evolution v1 and v2 save a checkpoint after each completed outer
generation. Resume with the checkpoint path, original seed, database training
ID, and the desired total generation count:

```bash
.zvesti_venv/bin/python -m neat_ai.cli.deck_builder_training \
  --seeds 104729 \
  --resume-seed 104729 \
  --checkpoint PATH_TO_CHECKPOINT \
  --resume-training-id 97 \
  --outer-generations 30
```

For v2, use the same arguments with
`python -m neat_ai.deck_pool_evolution_v2`.

The Pygame training library manages pause requests and checkpoint selection. A
direct terminal interruption is not equivalent to a UI pause and may mark the
run as failed.

## Outputs and environment variables

Without UI-provided paths, training data is written to `train.db`, and model
artifacts are written beneath `neat_ai/`. The Pygame UI supplies isolated paths
for each run.

Useful environment variables for scripted runs are:

| Variable | Purpose |
|---|---|
| `TRAIN_DB_PATH` | Training SQLite database destination. |
| `TRAINING_ARTIFACT_DIR` | Checkpoints, trained controllers, and final winners. |
| `TRAINING_TELEMETRY_PATH` | Append-only JSONL progress events. |
| `PLAYER_TRAINING_SUMMARY_PATH` | JSON summary for counter and matchup runs. |
| `TRAINING_PAUSE_REQUEST_PATH` | UI-managed pause marker path. |

Example with isolated output files:

```bash
TRAIN_DB_PATH=/tmp/dragon-training.db \
TRAINING_ARTIFACT_DIR=/tmp/dragon-training-artifacts \
TRAINING_TELEMETRY_PATH=/tmp/dragon-training.jsonl \
.zvesti_venv/bin/python -m neat_ai.cli.deck_builder_training \
  --seeds 104729 \
  --outer-generations 2 \
  --evaluator-generations 5
```

## Clearing training data

The cleanup command is a dry run unless `--yes` is supplied:

```bash
# Preview removal of one run
.zvesti_venv/bin/python -m neat_ai.clear_training_data --training-id 97

# Delete that run
.zvesti_venv/bin/python -m neat_ai.clear_training_data --training-id 97 --yes
```

Omitting `--training-id` targets all training data. Always inspect the dry-run
counts before using `--yes`.

For the authoritative option list of any command, run it with `--help`.
