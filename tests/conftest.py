"""Shared test setup."""

import pytest

from tests.git_env import GIT_REPO_VARS


@pytest.fixture(autouse=True)
def _git_stays_in_temporary_repositories(monkeypatch):
    """No test, nor anything it starts, inherits a variable that points git at a repository."""
    for name in GIT_REPO_VARS:
        monkeypatch.delenv(name, raising=False)
