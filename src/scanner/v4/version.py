"""Which version of Aints is running: the short commit of its own code, when that code runs from
a git checkout. Never a guess: when git can't say, the answer is None.
"""

import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

# Aints' own code: the `scanner` package, which holds v3 and v4.
_PACKAGE = Path(__file__).resolve().parent.parent
# A file that's always in Aints' own repository, to check git is answering about Aints.
_TRACKED = _PACKAGE / "__init__.py"


def aints_commit(
    run: Callable[..., Any] = subprocess.run,
) -> tuple[str, bool] | None:
    """(short commit, whether Aints' own code has uncommitted changes), or None.

    None when git isn't installed, Aints isn't in a checkout, its code isn't tracked by the
    repository around it (say, a virtual environment inside some other project), or git fails or
    times out at any step, including the check for local changes.
    """

    def git(*args: str) -> str:
        done = run(
            ["git", "-C", str(_PACKAGE), *args],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
        return str(done.stdout)

    try:
        git("ls-files", "--error-unmatch", str(_TRACKED))
        commit = git("rev-parse", "--short", "HEAD").strip()
        changes = git("status", "--porcelain", "--", str(_PACKAGE))
    except (OSError, subprocess.SubprocessError):
        return None
    return (commit, bool(changes.strip())) if commit else None
