import os
import shutil
from pathlib import Path


MIN_FREE_DISK_BYTES = 1 << 30
PAUSE_REQUEST_ENV = "TRAINING_PAUSE_REQUEST_PATH"


class TrainingPauseRequested(Exception):
    """Stop the CLI cleanly after the UI requested checkpoint rollback."""


def ensure_training_disk_space(path: Path) -> None:
    if shutil.disk_usage(path).free < MIN_FREE_DISK_BYTES:
        raise RuntimeError("At least 1 GiB of free disk space is required")


def pause_requested() -> bool:
    pause_path = os.environ.get(PAUSE_REQUEST_ENV)
    return bool(pause_path and Path(pause_path).exists())
