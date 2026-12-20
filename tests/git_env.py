"""Keep tests' git commands inside their own temporary repositories (#100).

Git exports variables such as GIT_DIR to hooks. Pushing from a worktree, the pre-push hook's GIT_DIR
points into the real repository, and a test's git commands in a temporary folder would follow it.
"""

import os
import subprocess  # nosec B404: fixed git command, no shell

# A backstop, in case git can't be asked.
_CORE = {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY"}


def _repo_vars() -> frozenset[str]:
    """Every variable git says can point it at a repository, asked with a clean environment."""
    listed = subprocess.run(  # nosec B603 B607: fixed git command, no shell
        ["git", "rev-parse", "--local-env-vars"],
        env={"PATH": os.environ.get("PATH", "")},
        capture_output=True,
        text=True,
        check=False,
    ).stdout.split()
    return frozenset(_CORE | set(listed))


GIT_REPO_VARS = _repo_vars()


def without_git_repo_vars(env: dict[str, str]) -> dict[str, str]:
    """A copy of `env` with nothing in it that could point git at a repository."""
    return {name: value for name, value in env.items() if name not in GIT_REPO_VARS}
