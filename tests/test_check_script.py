"""Tests for scripts/check.sh's virtualenv guard.

Run outside a virtualenv, check.sh would audit and test whatever Python is on the PATH, not the
project's environment. So it stops early with a clear message, except in CI, which sets CI=true
and installs dependencies into its own Python.
"""

import os
import subprocess
from pathlib import Path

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
    env = {k: v for k, v in os.environ.items() if k not in dropped}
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
