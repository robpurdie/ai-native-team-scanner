"""Tests run git only on their own temporary repositories, never on Aints' (#100).

Git exports variables such as GIT_DIR to hooks. Pushing from a worktree, the pre-push hook's
GIT_DIR points into the real repository, and a test's `git init` or `git commit` in a temporary
folder followed it there. These tests fail if any such variable can reach a test.
"""

import os

from tests.git_env import GIT_REPO_VARS, without_git_repo_vars


def test_the_variables_that_point_git_at_a_repository_are_known():
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        assert name in GIT_REPO_VARS


def test_no_variable_that_points_git_at_a_repository_reaches_a_test():
    # Names only: a failure must not print the environment, which can hold tokens.
    leaked = sorted(name for name in os.environ if name in GIT_REPO_VARS)
    assert leaked == []


def test_without_git_repo_vars_keeps_everything_else():
    env = {"GIT_DIR": "/elsewhere/.git", "GIT_INDEX_FILE": "/elsewhere/index", "PATH": "/bin"}
    assert without_git_repo_vars(env) == {"PATH": "/bin"}
