"""v4: signal 6, changes arrive with tests. Detection, configuration and assessment."""

import pytest

from scanner.v4.assessment import WHOLE_REPOSITORY, assess
from scanner.v4.config import BUILTIN_TEST_PATTERNS, load_test_patterns
from scanner.v4.detectors import arrives_with_tests, changes_code, classify_file
from scanner.v4.models import FileKind, Level, SignalStatus, TestFilePatterns
from tests.v4_helpers import NO_CODEOWNERS, NO_LISTS, WINDOW, pr, prs

PATTERNS = TestFilePatterns(builtin=BUILTIN_TEST_PATTERNS)
WITH_TESTS = ("src/app.py", "tests/test_app.py")
WITHOUT_TESTS = ("src/app.py",)


def run(pulls, patterns=PATTERNS):
    return assess("example-org/example-repo", WINDOW, pulls, NO_CODEOWNERS, NO_LISTS, patterns)


def signal6(result, name=WHOLE_REPOSITORY):
    group = next(g for g in result.groups if g.name == name)
    return next(s for s in group.signals if s.key == "6")


def team(result, name=WHOLE_REPOSITORY):
    return next(g for g in result.groups if g.name == name)


def mix(met, total):
    """`total` code-changing PRs, `met` of them with tests."""
    return prs(met, files=WITH_TESTS) + prs(total - met, start=met + 1, files=WITHOUT_TESTS)


class TestClassifyFile:
    @pytest.mark.parametrize(
        "path",
        [
            "tests/test_app.py",
            "src/test_app.py",
            "pkg/app_test.go",
            "web/Button.test.tsx",
            "web/button.spec.js",
            "src/test/java/AppTest.java",
            "spec/models/user_spec.rb",
            "app/__tests__/thing.js",
            "tests/fixtures/data.json",
        ],
    )
    def test_test_files(self, path):
        assert classify_file(path, PATTERNS) is FileKind.TEST

    @pytest.mark.parametrize("path", ["README.md", "docs/guide.html", "LICENSE", "notes.rst"])
    def test_docs(self, path):
        assert classify_file(path, PATTERNS) is FileKind.DOCS

    @pytest.mark.parametrize(
        "path",
        ["pyproject.toml", ".github/workflows/ci.yml", ".flake8", "package.json", "poetry.lock"],
    )
    def test_config(self, path):
        assert classify_file(path, PATTERNS) is FileKind.CONFIG

    @pytest.mark.parametrize("path", ["src/app.py", "main.go", "web/Button.tsx", "Makefile"])
    def test_code(self, path):
        assert classify_file(path, PATTERNS) is FileKind.CODE

    def test_a_configured_pattern_catches_a_missed_language(self):
        path = "src/FooCheck.scala"
        assert classify_file(path, PATTERNS) is FileKind.CODE
        configured = TestFilePatterns(builtin=BUILTIN_TEST_PATTERNS, configured=("*Check.scala",))
        assert classify_file(path, configured) is FileKind.TEST


class TestChangesCodeAndTests:
    def test_docs_only_config_only_and_test_only_do_not_change_code(self):
        assert not changes_code(pr(files=("README.md", "docs/a.md")), PATTERNS)
        assert not changes_code(pr(files=("pyproject.toml", ".github/x.yml")), PATTERNS)
        assert not changes_code(pr(files=("tests/test_a.py",)), PATTERNS)

    def test_code_with_docs_changes_code(self):
        assert changes_code(pr(files=("README.md", "src/app.py")), PATTERNS)

    def test_arrives_with_tests(self):
        assert arrives_with_tests(pr(files=WITH_TESTS), PATTERNS)
        assert not arrives_with_tests(pr(files=WITHOUT_TESTS), PATTERNS)


class TestLoadTestPatterns:
    def test_no_config_gives_built_in_patterns(self):
        patterns = load_test_patterns(None)
        assert patterns.builtin == BUILTIN_TEST_PATTERNS
        assert patterns.configured == ()

    def test_config_adds_to_built_in_patterns(self, tmp_path):
        path = tmp_path / "aints.toml"
        path.write_text('test_patterns = ["*Check.scala", "checks/"]\n')
        patterns = load_test_patterns(path)
        assert patterns.builtin == BUILTIN_TEST_PATTERNS
        assert patterns.configured == ("*Check.scala", "checks/")

    def test_config_without_patterns_is_fine(self, tmp_path):
        path = tmp_path / "aints.toml"
        path.write_text('agent_accounts = ["a"]\n')
        assert load_test_patterns(path).configured == ()

    def test_wrong_type_is_rejected(self, tmp_path):
        path = tmp_path / "aints.toml"
        path.write_text('test_patterns = "tests/"\n')
        with pytest.raises(ValueError, match="test_patterns"):
            load_test_patterns(path)

    def test_this_repos_config_loads(self):
        assert load_test_patterns("aints.toml").builtin == BUILTIN_TEST_PATTERNS


class TestSignal6Levels:
    @pytest.mark.parametrize(
        ("met", "level"),
        [
            (49, Level.EXPLORING),
            (50, Level.PRACTICING),
            (74, Level.PRACTICING),
            (75, Level.SHARING),
        ],
    )
    def test_boundaries_out_of_100_prs(self, met, level):
        result = signal6(run(mix(met, 100)))
        assert result.status is SignalStatus.ASSESSED
        assert (result.met, result.total) == (met, 100)
        assert result.level is level

    def test_docs_and_config_only_prs_are_excluded(self):
        pulls = mix(5, 10)
        pulls += prs(20, start=100, files=("README.md",))
        pulls += prs(20, start=200, files=("pyproject.toml",))
        result = signal6(run(pulls))
        assert (result.met, result.total) == (5, 10)

    def test_bot_prs_are_excluded(self):
        pulls = mix(10, 10) + prs(10, start=100, author="dependabot[bot]", files=WITHOUT_TESTS)
        assert (signal6(run(pulls)).met, signal6(run(pulls)).total) == (10, 10)

    def test_lists_the_prs_that_arrived_without_tests(self):
        assert signal6(run(mix(8, 10))).without == (9, 10)

    def test_no_code_changing_prs_is_unknown(self):
        result = run(prs(10, files=("README.md",)))
        assert signal6(result).status is SignalStatus.UNKNOWN
        assert team(result).level.engineering is None

    def test_configured_patterns_change_the_reading(self):
        pulls = prs(10, files=("src/Foo.scala", "src/FooCheck.scala"))
        assert signal6(run(pulls)).met == 0
        configured = TestFilePatterns(builtin=BUILTIN_TEST_PATTERNS, configured=("*Check.scala",))
        assert signal6(run(pulls, configured)).met == 10


class TestTeamLevelInThisVersion:
    def test_every_other_counting_signal_is_not_built(self):
        group = team(run(mix(10, 10)))
        not_built = [s.key for s in group.signals if s.status is SignalStatus.NOT_BUILT]
        assert not_built == ["1", "3", "5b", "5c", "7"]
        config = next(s for s in group.signals if s.key == "4")
        assert config.status is SignalStatus.UNKNOWN  # these PRs carry no config data
        spread = next(s for s in group.signals if s.key == "8")
        assert spread.status is SignalStatus.UNKNOWN  # these PRs carry no review data
        ci = next(s for s in group.signals if s.key == "5a")
        assert ci.status is SignalStatus.UNKNOWN  # these PRs carry no CI data
        verification = next(s for s in group.signals if s.key == "2")
        assert verification.status is SignalStatus.UNKNOWN  # no agent-involved PRs

    def test_all_changes_with_tests_is_capped_at_practicing(self):
        level = team(run(mix(10, 10))).level
        assert level.engineering is Level.PRACTICING
        assert level.engineering_held_back is True
        assert level.delegation is None

    def test_no_changes_with_tests_is_exploring(self):
        level = team(run(mix(0, 10))).level
        assert level.engineering is Level.EXPLORING
        assert level.engineering_held_back is False

    def test_not_enough_data_gives_no_level(self):
        assert team(run(mix(9, 9))).level.no_level_reason == "not enough data"


class TestSignal6Finding:
    def test_finding_lists_prs_without_tests_and_asks_how_they_knew(self):
        result = run(mix(8, 10))
        finding = next(
            f for f in result.findings if f.title.startswith("Changes arrive with tests")
        )
        assert "8 of 10" in finding.observation
        assert "#9" in finding.observation and "#10" in finding.observation
        assert "How did you know they worked?" in finding.question
        assert finding.hypothesis and finding.would_prove_wrong

    def test_no_finding_when_signal_6_is_unknown(self):
        result = run(prs(10, files=("README.md",)))
        assert not any(f.title.startswith("Changes arrive with tests") for f in result.findings)

    def test_assessment_records_the_patterns_used(self):
        configured = TestFilePatterns(builtin=BUILTIN_TEST_PATTERNS, configured=("*Check.scala",))
        assert run(mix(1, 1), configured).test_patterns == configured

    def test_default_patterns_when_none_given(self):
        result = assess("example-org/example-repo", WINDOW, mix(1, 1), NO_CODEOWNERS, NO_LISTS)
        assert result.test_patterns == PATTERNS
