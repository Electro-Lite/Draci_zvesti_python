import hashlib
import subprocess
from pathlib import Path


def file_sha256(path: Path) -> str | None:
    if not path.exists():
        return None

    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        for block in iter(lambda: file_handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git_metadata(project_root: Path) -> dict:
    """Return optional repository information for reproducible training runs."""

    def run_git(*arguments):
        try:
            completed = subprocess.run(
                ["git", *arguments],
                cwd=project_root,
                check=False,
                capture_output=True,
                text=True,
            )
        except OSError:
            return None
        return completed.stdout.strip() if completed.returncode == 0 else None

    return {
        "commit": run_git("rev-parse", "HEAD"),
        "branch": run_git("branch", "--show-current"),
        "dirty": bool(run_git("status", "--porcelain")),
    }


def database_hashes(project_root: Path) -> dict:
    return {
        "cards": file_sha256(project_root / "data" / "cards.db"),
        "decks": file_sha256(project_root / "data" / "decks.db"),
    }
