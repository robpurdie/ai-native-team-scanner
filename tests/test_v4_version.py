"""v4: which version of Aints ran, read from git when Aints runs from a checkout."""

import re
import subprocess
from types import SimpleNamespace

import pytest

from scanner.v4.version import aints_commit


def fake_git(commit="494a8a2", status="", fail=None, error=None):
    """A stand-in for subprocess.run. `fail` names the git subcommand that fails with `error`."""
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        subcommand = next(a for a in args[3:] if not a.startswith("-"))
        if subcommand == fail:
            raise error or subprocess.CalledProcessError(128, args)
        out = {"rev-parse": commit + "\n", "status": status}.get(subcommand, "")
        return SimpleNamespace(stdout=out, returncode=0)

    run.calls = calls
    return run


class TestAintsCommit:
    def test_a_clean_checkout_gives_its_short_commit(self):
        assert aints_commit(run=fake_git()) == ("494a8a2", False)

    def test_changed_or_new_files_in_the_code_that_ran_are_local_changes(self):
        assert aints_commit(run=fake_git(status=" M src/scanner/v4/reporter.py\n")) == (
            "494a8a2",
            True,
        )

    def test_asks_git_about_the_folder_aints_lives_in_not_the_current_one(self):
        run = fake_git()
        aints_commit(run=run)
        for args in run.calls:
            assert args[:3] == ["git", "-C", args[2]]
            assert args[2].endswith("scanner")

    def test_status_is_asked_only_of_aints_own_code(self):
        run = fake_git()
        aints_commit(run=run)
        status = next(args for args in run.calls if "status" in args)
        assert status[-2] == "--" and status[-1].endswith("scanner")

    @pytest.mark.parametrize(
        "fail, error",
        [
            ("ls-files", FileNotFoundError("git")),  # git isn't installed
            ("ls-files", None),  # not a checkout, or Aints isn't tracked by the enclosing repo
            ("rev-parse", None),
            ("rev-parse", subprocess.TimeoutExpired("git", 5)),
            ("status", None),  # can't tell whether there are local changes
            ("status", subprocess.TimeoutExpired("git", 5)),
            ("status", OSError("no")),
        ],
    )
    def test_anything_git_cant_say_leaves_the_version_out(self, fail, error):
        assert aints_commit(run=fake_git(fail=fail, error=error)) is None

    def test_this_checkout(self):
        found = aints_commit()
        assert found is not None
        commit, changed = found
        assert re.fullmatch(r"[0-9a-f]{7,40}", commit)
        assert isinstance(changed, bool)
