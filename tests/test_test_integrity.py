"""Tests for scripts/check_test_integrity.py and scripts/coverage_ratchet.py.

These checks stop a change from weakening the tests that verify it: deleting tests,
skipping them, removing assertions, or lowering coverage, without explicit human approval.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


integrity = _load("check_test_integrity")
ratchet = _load("coverage_ratchet")


def diff_for(path, removed=(), added=(), deleted_file=False):
    """Build a minimal unified diff for one file."""
    lines = [f"diff --git a/{path} b/{path}"]
    if deleted_file:
        lines.append("deleted file mode 100644")
        lines += [f"--- a/{path}", "+++ /dev/null"]
    else:
        lines += [f"--- a/{path}", f"+++ b/{path}"]
    lines.append("@@ -1,1 +1,1 @@")
    lines += [f"-{line}" for line in removed]
    lines += [f"+{line}" for line in added]
    return "\n".join(lines) + "\n"


class TestTestIntegrity:
    def test_no_changes_passes(self):
        assert integrity.find_violations("") == []

    def test_adding_tests_passes(self):
        diff = diff_for("tests/test_x.py", added=["def test_new():", "    assert compute() == 1"])
        assert integrity.find_violations(diff) == []

    def test_deleting_a_test_file_is_flagged(self):
        diff = diff_for("tests/test_x.py", removed=["def test_a():"], deleted_file=True)
        violations = integrity.find_violations(diff)
        assert any("deleted test file" in v for v in violations)

    def test_removing_a_test_function_is_flagged(self):
        diff = diff_for("tests/test_x.py", removed=["def test_old_behavior():"])
        violations = integrity.find_violations(diff)
        assert any("test_old_behavior" in v for v in violations)

    def test_renaming_a_test_function_is_flagged(self):
        diff = diff_for("tests/test_x.py", removed=["def test_old():"], added=["def test_new():"])
        violations = integrity.find_violations(diff)
        assert any("test_old" in v for v in violations)

    def test_moving_a_test_within_the_diff_passes(self):
        diff = diff_for("tests/test_a.py", removed=["def test_moved():"]) + diff_for(
            "tests/test_b.py", added=["def test_moved():"]
        )
        assert integrity.find_violations(diff) == []

    def test_adding_a_skip_marker_is_flagged(self):
        diff = diff_for("tests/test_x.py", added=["@pytest.mark.skip(reason='flaky')"])
        assert any("skip" in v for v in integrity.find_violations(diff))

    def test_adding_xfail_is_flagged(self):
        diff = diff_for("tests/test_x.py", added=["@pytest.mark.xfail"])
        assert any("xfail" in v for v in integrity.find_violations(diff))

    def test_adding_pytest_skip_call_is_flagged(self):
        diff = diff_for("tests/test_x.py", added=["    pytest.skip('later')"])
        assert any("skip" in v for v in integrity.find_violations(diff))

    def test_removing_more_assertions_than_added_is_flagged(self):
        diff = diff_for(
            "tests/test_x.py",
            removed=["    assert a == 1", "    assert b == 2"],
            added=["    assert a == 1"],
        )
        assert any("assertion" in v for v in integrity.find_violations(diff))

    def test_rewriting_assertions_one_for_one_passes(self):
        diff = diff_for(
            "tests/test_x.py", removed=["    assert a == 1"], added=["    assert a == 2"]
        )
        assert integrity.find_violations(diff) == []

    def test_lowering_cov_fail_under_is_flagged(self):
        diff = diff_for(
            "scripts/check.sh",
            removed=["pytest --cov=src --cov-fail-under=80"],
            added=["pytest --cov=src --cov-fail-under=70"],
        )
        assert any("coverage threshold" in v for v in integrity.find_violations(diff))

    def test_removing_cov_fail_under_is_flagged(self):
        diff = diff_for(
            "scripts/check.sh",
            removed=["pytest --cov=src --cov-fail-under=80"],
            added=["pytest --cov=src"],
        )
        assert any("coverage threshold" in v for v in integrity.find_violations(diff))

    def test_raising_cov_fail_under_passes(self):
        diff = diff_for(
            "scripts/check.sh",
            removed=["pytest --cov-fail-under=80"],
            added=["pytest --cov-fail-under=85"],
        )
        assert integrity.find_violations(diff) == []

    def test_lowering_fail_under_in_config_is_flagged(self):
        diff = diff_for("pyproject.toml", removed=["fail_under = 80"], added=["fail_under = 60"])
        assert any("coverage threshold" in v for v in integrity.find_violations(diff))

    def test_skip_text_inside_a_string_is_not_flagged(self):
        diff = diff_for(
            "tests/test_x.py", added=["    example = \"@pytest.mark.skip(reason='x')\""]
        )
        assert integrity.find_violations(diff) == []

    def test_skipif_marker_is_flagged(self):
        diff = diff_for("tests/test_x.py", added=["@pytest.mark.skipif(True, reason='x')"])
        assert any("skip" in v for v in integrity.find_violations(diff))

    def test_skip_words_outside_tests_are_ignored(self):
        diff = diff_for("src/scanner/cli.py", added=["    # skip empty lines"])
        assert integrity.find_violations(diff) == []

    def test_approval_overrides_violations(self):
        diff = diff_for("tests/test_x.py", removed=["def test_old():"])
        assert integrity.main(["--diff-text", diff]) == 1
        assert integrity.main(["--diff-text", diff, "--approved"]) == 0


class TestCoverageRatchet:
    def test_equal_coverage_passes(self):
        assert ratchet.check(base=82.0, head=82.0) is None

    def test_higher_coverage_passes(self):
        assert ratchet.check(base=82.0, head=85.5) is None

    def test_small_rounding_dip_passes(self):
        assert ratchet.check(base=82.0, head=81.95) is None

    def test_lower_coverage_is_flagged(self):
        message = ratchet.check(base=82.0, head=80.0)
        assert message is not None
        assert "82.00" in message and "80.00" in message

    def test_approval_overrides_drop(self, tmp_path):
        base = tmp_path / "base.json"
        head = tmp_path / "head.json"
        base.write_text('{"totals": {"percent_covered": 82.0}}')
        head.write_text('{"totals": {"percent_covered": 75.0}}')
        assert ratchet.main([str(base), str(head)]) == 1
        assert ratchet.main([str(base), str(head), "--approved"]) == 0


class TestWarnMode:
    """The pre-push hook warns instead of blocking; CI always blocks.

    A label can only go on a PR, and a PR needs a pushed branch, so blocking before the push
    would stop every legitimate test change. CI and the human label are the real control, so
    --warn is refused wherever CI or GITHUB_ACTIONS is true.
    """

    WEAKENING = diff_for("tests/test_x.py", removed=["def test_old():"])

    @pytest.fixture(autouse=True)
    def _outside_ci(self, monkeypatch):
        monkeypatch.delenv("CI", raising=False)
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)

    def test_warn_lists_violations_and_passes(self, capsys):
        assert integrity.main(["--diff-text", self.WEAKENING, "--warn"]) == 0
        out = capsys.readouterr().out
        assert "test removed: test_old" in out
        assert "CI will block" in out
        assert "until a human applies the 'approved: test changes' label" in out

    def test_warn_without_violations_passes_quietly(self, capsys):
        diff = diff_for("tests/test_x.py", added=["def test_new():"])
        assert integrity.main(["--diff-text", diff, "--warn"]) == 0
        out = capsys.readouterr().out
        assert "no weakened tests" in out
        assert "CI will block" not in out

    def test_warn_is_refused_when_ci_is_true(self, monkeypatch, capsys):
        monkeypatch.setenv("CI", "true")
        assert integrity.main(["--diff-text", self.WEAKENING, "--warn"]) == 1
        assert "ignored in CI" in capsys.readouterr().out

    def test_warn_is_refused_when_github_actions_is_true(self, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        assert integrity.main(["--diff-text", self.WEAKENING, "--warn"]) == 1
        assert "ignored in CI" in capsys.readouterr().out

    def test_without_warn_still_blocks_outside_ci(self):
        assert integrity.main(["--diff-text", self.WEAKENING]) == 1
