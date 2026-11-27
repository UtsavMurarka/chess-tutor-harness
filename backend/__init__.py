"""Settings come from environment variables, or from a git-ignored .env file in the project root."""
import os
from pathlib import Path


def load_env(path):
    """Read KEY=value lines into os.environ. Blank values and # comments are skipped,
    and a variable already set in the shell wins."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key and value and not key.startswith("#"):
            os.environ.setdefault(key, value)


# Runs before any other backend module reads its settings.
load_env(Path(__file__).parent.parent / ".env")
