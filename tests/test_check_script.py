"""Tests for scripts/check.sh.

Virtualenv guard: run outside a virtualenv, check.sh would audit and test whatever Python is on
the PATH, not the project's environment. So it stops early with a clear message, except in CI,
which sets CI=true and installs dependencies into its own Python.

Test integrity, local vs CI: the pre-push hook calls check.sh --local, which only warns about
weakened tests, because the label that approves them can only go on a pushed PR. Without --local,
and always in CI, the check blocks.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from tests.git_env import without_git_repo_vars

REPO = Path(__file__).resolve().parent.parent
CHECK = REPO / "scripts" / "check.sh"
STUB_EXIT = 3


def run_check(tmp_path, **env_overrides):
    """Run check.sh with a stub `black` first on PATH, so it stops at the first real check."""
    stub_dir = tmp_path / "bin"
    stub_dir.mkdir()
    stub = stub_dir / "black"
    stub.write_text(f"#!/usr/bin/env bash\nexit {STUB_EXIT}\n")
    stub.chmod(0o755)

    # Drop CI's own PR context too, so the label check never reaches the real PR from a test.
    dropped = (
        "VIRTUAL_ENV",
        "CI",
        "TEST_CHANGES_APPROVED",
        "PR_NUMBER",
        "GITHUB_EVENT_PATH",
        "GITHUB_REPOSITORY",
    )
    env = without_git_repo_vars({k: v for k, v in os.environ.items() if k not in dropped})
    env["PATH"] = f"{stub_dir}{os.pathsep}{env['PATH']}"
    env.update(env_overrides)
    return subprocess.run(
        ["bash", str(CHECK)], cwd=REPO, env=env, capture_output=True, text=True, timeout=60
    )


def test_fails_fast_outside_a_virtualenv(tmp_path):
    result = run_check(tmp_path)
    assert result.returncode != 0
    assert result.returncode != STUB_EXIT
    assert "activate the project's virtualenv" in result.stderr.lower()
    assert "==> black" not in result.stdout


def test_runs_checks_inside_a_virtualenv(tmp_path):
    result = run_check(tmp_path, VIRTUAL_ENV=str(REPO / "venv"))
    assert "==> black" in result.stdout
    assert result.returncode == STUB_EXIT


def test_runs_checks_in_ci_without_a_virtualenv(tmp_path):
    result = run_check(tmp_path, CI="true")
    assert "==> black" in result.stdout
    assert result.returncode == STUB_EXIT


def test_label_approval_runs_first_and_fails_closed_without_a_pr(tmp_path):
    # No PR number or event file: the label check can't tell who applied the label, so it fails
    # before any other check runs.
    result = run_check(tmp_path, CI="true", TEST_CHANGES_APPROVED="true")
    assert "==> label approval" in result.stdout
    assert result.returncode != 0
    assert result.returncode != STUB_EXIT
    assert "==> black" not in result.stdout
    assert "pull request" in result.stderr.lower()


def test_label_approval_is_skipped_without_the_label(tmp_path):
    result = run_check(tmp_path, CI="true")
    assert "==> label approval" not in result.stdout


# --- Test integrity: warns before a push with --local, blocks without it and always in CI ---

TOOLS = ("black", "isort", "flake8", "mypy", "bandit", "pip-audit", "pytest")
GIT_CONFIG = ("user.name=test", "user.email=test@example.com", "commit.gpgsign=false")
GIT = ("git", *(arg for setting in GIT_CONFIG for arg in ("-c", setting)))


def _git(repo, *args):
    subprocess.run(
        [*GIT, *args],
        cwd=repo,
        env=without_git_repo_vars(dict(os.environ)),
        check=True,
        capture_output=True,
        text=True,
    )


def weakened_repo(tmp_path):
    """A throwaway repo with check.sh, whose last commit removes a test function."""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    for name in ("check.sh", "check_test_integrity.py", "check_label_approval.py"):
        shutil.copy2(REPO / "scripts" / name, repo / "scripts" / name)
    (repo / "tests").mkdir()
    test_file = repo / "tests" / "test_x.py"
    test_file.write_text(
        "def test_kept():\n    assert True\n\n\ndef test_old():\n    assert True\n"
    )
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "tag", "base")
    test_file.write_text("def test_kept():\n    assert True\n")
    _git(repo, "commit", "-q", "-am", "remove a test")
    return repo


def run_check_in(repo, tmp_path, *args, failing=None, **env_overrides):
    """Run check.sh in `repo` with every tool stubbed to pass, except `failing`, which exits 3.

    The real check_test_integrity.py runs, on the stub `python` that points at this Python.
    """
    stub_dir = tmp_path / "bin"
    stub_dir.mkdir()
    for tool in TOOLS:
        stub = stub_dir / tool
        code = STUB_EXIT if tool == failing else 0
        stub.write_text(f"#!/usr/bin/env bash\nexit {code}\n")
        stub.chmod(0o755)
    (stub_dir / "python").symlink_to(sys.executable)

    dropped = (
        "VIRTUAL_ENV",
        "CI",
        "GITHUB_ACTIONS",
        "TEST_CHANGES_APPROVED",
        "PR_NUMBER",
        "GITHUB_EVENT_PATH",
        "GITHUB_REPOSITORY",
    )
    env = without_git_repo_vars({k: v for k, v in os.environ.items() if k not in dropped})
    env["PATH"] = f"{stub_dir}{os.pathsep}{env['PATH']}"
    env["BASE_REF"] = "base"
    env.update(env_overrides)
    return subprocess.run(
        ["bash", str(repo / "scripts" / "check.sh"), *args],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_local_flag_warns_about_weakened_tests_and_passes(tmp_path):
    repo = weakened_repo(tmp_path)
    result = run_check_in(repo, tmp_path, "--local", VIRTUAL_ENV="venv")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "test removed: test_old" in result.stdout
    assert "CI will block" in result.stdout
    assert "==> pytest" in result.stdout


def test_without_local_flag_weakened_tests_block(tmp_path):
    repo = weakened_repo(tmp_path)
    result = run_check_in(repo, tmp_path, VIRTUAL_ENV="venv")
    assert result.returncode != 0
    assert "test removed: test_old" in result.stdout
    assert "==> pytest" not in result.stdout


def test_ci_blocks_weakened_tests(tmp_path):
    repo = weakened_repo(tmp_path)
    result = run_check_in(repo, tmp_path, CI="true")
    assert result.returncode != 0
    assert "test removed: test_old" in result.stdout
    assert "==> pytest" not in result.stdout


def test_ci_blocks_weakened_tests_even_with_local_flag(tmp_path):
    repo = weakened_repo(tmp_path)
    result = run_check_in(repo, tmp_path, "--local", CI="true")
    assert result.returncode != 0
    assert "ignored in CI" in result.stdout
    assert "==> pytest" not in result.stdout


def test_github_actions_blocks_weakened_tests_even_with_local_flag(tmp_path):
    repo = weakened_repo(tmp_path)
    result = run_check_in(repo, tmp_path, "--local", VIRTUAL_ENV="venv", GITHUB_ACTIONS="true")
    assert result.returncode != 0
    assert "ignored in CI" in result.stdout
    assert "==> pytest" not in result.stdout


def test_local_flag_still_fails_on_another_check_before_integrity(tmp_path):
    repo = weakened_repo(tmp_path)
    result = run_check_in(repo, tmp_path, "--local", failing="flake8", VIRTUAL_ENV="venv")
    assert result.returncode == STUB_EXIT


def test_local_flag_still_fails_on_a_check_after_integrity(tmp_path):
    repo = weakened_repo(tmp_path)
    result = run_check_in(repo, tmp_path, "--local", failing="pytest", VIRTUAL_ENV="venv")
    assert "CI will block" in result.stdout
    assert result.returncode == STUB_EXIT


def _git_dir_contents(git_dir):
    return {p.relative_to(git_dir): p.read_bytes() for p in git_dir.rglob("*") if p.is_file()}


def test_git_variables_pointing_at_another_repository_cannot_change_it(tmp_path, monkeypatch):
    # The pre-push hook, run from a worktree, exports GIT_DIR pointing into the real repository
    # (#100). A decoy repository with a worktree stands in for it here.
    decoy = tmp_path / "decoy"
    decoy.mkdir()
    (decoy / "README").write_text("decoy\n")
    _git(decoy, "init", "-q")
    _git(decoy, "add", ".")
    _git(decoy, "commit", "-q", "-m", "decoy")
    _git(decoy, "worktree", "add", "-q", str(tmp_path / "decoy-wt"))
    before = _git_dir_contents(decoy / ".git")
    monkeypatch.setenv("GIT_DIR", str(decoy / ".git" / "worktrees" / "decoy-wt"))
    monkeypatch.setenv("GIT_WORK_TREE", str(tmp_path / "decoy-wt"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(decoy / ".git" / "worktrees" / "decoy-wt" / "index"))

    repo = weakened_repo(tmp_path)
    result = run_check_in(repo, tmp_path, "--local", VIRTUAL_ENV="venv")

    assert _git_dir_contents(decoy / ".git") == before
    assert "test removed: test_old" in result.stdout, result.stdout + result.stderr
    assert (repo / ".git" / "refs" / "tags" / "base").is_file()


def test_unknown_argument_fails_before_any_check(tmp_path):
    repo = weakened_repo(tmp_path)
    result = run_check_in(repo, tmp_path, "--warn", VIRTUAL_ENV="venv")
    assert result.returncode != 0
    assert result.returncode != STUB_EXIT
    assert "==> black" not in result.stdout
