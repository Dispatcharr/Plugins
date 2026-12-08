"""Read repository fixtures even when the calling workflow uses sparse checkout."""

from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[3]


def read_repo_file(path: Path) -> str:
    try:
        return path.read_text()
    except FileNotFoundError:
        # HEAD is the tested revision, including the PR merge when testing a PR.
        relative = path.resolve().relative_to(ROOT).as_posix()
        return subprocess.run(
            ["git", "show", f"HEAD:{relative}"], cwd=ROOT, check=True,
            capture_output=True, text=True,
        ).stdout
