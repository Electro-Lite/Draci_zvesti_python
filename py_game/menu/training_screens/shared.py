"""Constants shared by the Training Arena screens."""

from py_game.training_service import TrainingKind


COUNTER_KINDS = {TrainingKind.PLAYER_DECK, TrainingKind.COUNTER_V2}
COUNTER_KIND_VALUES = {kind.value for kind in COUNTER_KINDS}
