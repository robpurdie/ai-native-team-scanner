"""v4: signal 5a, CI ran on merged PRs. Fetching, detection and assessment. No network.

CI ran means at least one check run or commit status on the PR's final commit, created at or
before the merge. Without permission to read checks, the signal is unknown, never 0%.
"""

from datetime import timedelta

import pytest
from github import GithubException

from scanner.v4.assessment import CANT_SEE, NOT_YET_CHECKED, WHOLE_REPOSITORY, assess
from scanner.v4.detectors import ci_ran
from scanner.v4.github_source import fetch_merged_prs
from scanner.v4.models import Level, SignalStatus
from scanner.v4.thresholds import CI_RAN
from tests.v4_helpers import (
    MERGED_AT,
    NO_CODEOWNERS,
    NO_LISTS,
    WINDOW,
    load_recorded,
    mock_repo,
    pr,
    prs,
)

BEFORE = MERGED_AT - timedelta(minutes=10)
AFTER = MERGED_AT + timedelta(minutes=10)
CHECK_RUNS = "check runs"
STATUSES = "commit statuses"


def ran(count, start=1, **kwargs):
    return prs(count, start=start, ci_times=(BEFORE,), ci_unread=(), **kwargs)


def not_ran(count, start=1, **kwargs):
    return prs(count, start=start, ci_times=(), ci_unread=(), **kwargs)


def mix(met, total):
    """`total` merged PRs, CI ran on `met` of them."""
    return ran(met) + not_ran(total - met, start=met + 1)


def run(pulls):
    return assess("example-org/example-repo", WINDOW, pulls, NO_CODEOWNERS, NO_LISTS)


def team(result, name=WHOLE_REPOSITORY):
    return next(g for g in result.groups if g.name == name)


def signal5a(result, name=WHOLE_REPOSITORY):
    return next(s for s in team(result, name).signals if s.key == "5a")


def finding5a(result):
    return next(f for f in result.findings if f.title.startswith("CI ran on merged PRs"))


class TestThreshold:
    def test_starting_values(self):
        assert CI_RAN.practicing == 0.80
        assert CI_RAN.sharing == 0.95

    def test_carries_its_hypothesis_from_signals_md(self):
        assert "SIGNALS.md" in CI_RAN.source and "5" in CI_RAN.source
        assert "enforced by tooling" in CI_RAN.hypothesis
        assert CI_RAN.would_prove_wrong and CI_RAN.question


class TestCiRan:
    def test_check_before_the_merge_counts(self):
        assert ci_ran(pr(ci_times=(BEFORE,), ci_unread=())) is True

    def test_check_at_the_moment_of_merge_counts(self):
        assert ci_ran(pr(ci_times=(MERGED_AT,), ci_unread=())) is True

    def test_check_created_only_after_the_merge_does_not_count(self):
        assert ci_ran(pr(ci_times=(AFTER,), ci_unread=())) is False

    def test_one_before_among_several_after_counts(self):
        assert ci_ran(pr(ci_times=(AFTER, BEFORE, AFTER), ci_unread=())) is True

    def test_no_checks_at_all_is_did_not_run_not_unknown(self):
        assert ci_ran(pr(ci_times=(), ci_unread=())) is False

    def test_nothing_readable_is_unknown(self):
        assert ci_ran(pr(ci_times=(), ci_unread=(CHECK_RUNS, STATUSES))) is None

    def test_one_source_unreadable_and_nothing_before_merge_is_unknown(self):
        assert ci_ran(pr(ci_times=(AFTER,), ci_unread=(CHECK_RUNS,))) is None

    def test_one_source_unreadable_but_the_other_shows_ci_ran(self):
        assert ci_ran(pr(ci_times=(BEFORE,), ci_unread=(CHECK_RUNS,))) is True

    def test_pr_built_without_ci_data_is_unknown(self):
        assert ci_ran(pr()) is None


class TestAssessment:
    @pytest.mark.parametrize(
        "met, level",
        [
            (79, Level.EXPLORING),
            (80, Level.PRACTICING),
            (94, Level.PRACTICING),
            (95, Level.SHARING),
        ],
    )
    def test_boundaries(self, met, level):
        result = signal5a(run(mix(met, 100)))
        assert result.status is SignalStatus.ASSESSED
        assert result.level is level
        assert (result.met, result.total) == (met, 100)

    def test_lists_prs_where_ci_did_not_run(self):
        assert signal5a(run(mix(8, 10))).without == (9, 10)

    def test_no_permission_is_unknown_not_zero(self):
        pulls = prs(10, ci_times=(), ci_unread=(CHECK_RUNS, STATUSES))
        result = signal5a(run(pulls))
        assert result.status is SignalStatus.UNKNOWN
        assert result.level is None
        assert "couldn't read" in result.reason

    def test_one_unknown_pr_makes_the_signal_unknown(self):
        pulls = ran(9) + prs(1, start=10, ci_times=(), ci_unread=(CHECK_RUNS,))
        assert signal5a(run(pulls)).status is SignalStatus.UNKNOWN

    def test_no_checks_on_any_pr_is_assessed_at_zero(self):
        result = signal5a(run(not_ran(10)))
        assert result.status is SignalStatus.ASSESSED
        assert result.met == 0 and result.level is Level.EXPLORING

    def test_bot_prs_are_left_out(self):
        pulls = ran(10) + not_ran(5, start=100, author="dependabot[bot]")
        result = signal5a(run(pulls))
        assert (result.met, result.total) == (10, 10)

    def test_counts_every_merged_pr_not_only_code_changes(self):
        pulls = ran(5) + not_ran(5, start=6, files=("README.md",))
        result = signal5a(run(pulls))
        assert (result.met, result.total) == (5, 10)

    def test_ci_not_running_lowers_engineering(self):
        pulls = mix(5, 10)
        assert team(run(pulls)).level.engineering is Level.EXPLORING

    def test_5a_is_no_longer_listed_as_not_built(self):
        level = team(run(mix(10, 10))).level
        assert "5a" in level.assessed
        assert "5a" not in level.not_built


class TestNotYetChecked:
    def test_5b_and_5c_are_still_listed_and_5a_is_not(self):
        """Signals 5b (#110) and 5c (#111) are built now, so none of 5a, 5b and 5c is listed. The
        name is from when 5c was still listed; tests aren't renamed.
        """
        joined = " ".join(NOT_YET_CHECKED)
        assert "Signal 5b: Checks required before merging" not in joined
        assert "Signal 5c: Changes arrive through PRs" not in joined
        assert "Signal 5a" not in joined
        assert "Signal 5:" not in joined


class TestFinding:
    def test_has_all_four_parts_and_lists_prs_where_ci_did_not_run(self):
        finding = finding5a(run(mix(8, 10)))
        assert "8 of 10" in finding.observation
        assert "#9" in finding.observation and "#10" in finding.observation
        assert finding.hypothesis == CI_RAN.hypothesis
        assert finding.would_prove_wrong and finding.question

    def test_caveat_about_ci_elsewhere_sits_next_to_the_listed_prs(self):
        observation = finding5a(run(mix(8, 10))).observation
        listed = observation.index("#9")
        caveat = observation.index("somewhere other than GitHub")
        assert caveat > listed

    def test_no_caveat_when_ci_ran_everywhere(self):
        assert "somewhere other than GitHub" not in finding5a(run(mix(10, 10))).observation

    def test_ci_elsewhere_is_not_in_cant_see(self):
        result = run(mix(8, 10))
        assert not any("somewhere other than GitHub" in item for item in result.cant_see)
        assert not any("somewhere other than GitHub" in item for item in CANT_SEE)

    def test_unknown_finding_says_unknown_not_low_and_asks(self):
        pulls = prs(10, ci_times=(), ci_unread=(CHECK_RUNS, STATUSES))
        finding = finding5a(run(pulls))
        assert finding.title == f"CI ran on merged PRs, unknown: {WHOLE_REPOSITORY}"
        assert "couldn't be read" in finding.observation
        assert "unknown, not low" in finding.observation
        assert finding.question == CI_RAN.question

    def test_unreadable_checks_are_listed_as_cant_see(self):
        pulls = prs(10, ci_times=(), ci_unread=(CHECK_RUNS, STATUSES))
        assert any("check runs" in item.lower() for item in run(pulls).cant_see)

    def test_readable_checks_add_nothing_to_cant_see(self):
        assert not any("check runs" in item.lower() for item in run(mix(8, 10)).cant_see)


class TestFetchCi:
    def fetch(self, recorded=None):
        repo = mock_repo(recorded or load_recorded())
        return repo, {p.number: p for p in fetch_merged_prs(repo, WINDOW)}

    def test_reads_check_runs_and_statuses_on_the_final_commit(self):
        _, pulls = self.fetch()
        assert ci_ran(pulls[101]) is True  # a check run before the merge
        assert ci_ran(pulls[102]) is True  # a commit status before the merge
        assert ci_ran(pulls[99]) is False  # no checks at all
        assert pulls[99].ci_unread == ()

    def test_finds_the_final_commit_without_another_call(self):
        repo, _ = self.fetch()
        repo.get_commit.assert_not_called()

    def test_asks_for_every_check_run_not_only_the_latest(self):
        repo, _ = self.fetch()
        pull = next(p for p in repo.get_pulls.return_value if p.number == 101)
        head = next(c for c in pull.get_commits.return_value if c.sha == pull.head.sha)
        head.get_check_runs.assert_called_once_with(filter="all")

    def test_falls_back_to_get_commit_when_final_commit_is_not_listed(self):
        recorded = load_recorded()
        target = next(p for p in recorded["pulls"] if p["number"] == 101)
        target["commits"] = [{"sha": "other", "commit": {"message": "Fix rounding"}}]
        repo, pulls = self.fetch(recorded)
        repo.get_commit.assert_called_once_with(target["head"]["sha"])
        assert ci_ran(pulls[101]) is True

    def test_permission_error_marks_the_source_unread(self):
        recorded = load_recorded()
        target = next(p for p in recorded["pulls"] if p["number"] == 99)
        target["check_runs"] = "forbidden"
        target["statuses"] = "forbidden"
        _, pulls = self.fetch(recorded)
        assert set(pulls[99].ci_unread) == {CHECK_RUNS, STATUSES}
        assert ci_ran(pulls[99]) is None

    def test_forbidden_check_runs_with_a_status_before_the_merge_still_ran(self):
        recorded = load_recorded()
        target = next(p for p in recorded["pulls"] if p["number"] == 102)
        target["check_runs"] = "forbidden"
        _, pulls = self.fetch(recorded)
        assert pulls[102].ci_unread == (CHECK_RUNS,)
        assert ci_ran(pulls[102]) is True

    def test_other_errors_propagate(self):
        repo = mock_repo(load_recorded())
        pull = next(p for p in repo.get_pulls.return_value if p.number == 101)
        head = next(c for c in pull.get_commits.return_value if c.sha == pull.head.sha)
        head.get_check_runs.side_effect = GithubException(500, {"message": "boom"}, None)
        with pytest.raises(GithubException):
            fetch_merged_prs(repo, WINDOW)

    def test_check_run_without_a_start_time_does_not_count(self):
        recorded = load_recorded()
        target = next(p for p in recorded["pulls"] if p["number"] == 101)
        target["check_runs"] = [{"started_at": None}]
        _, pulls = self.fetch(recorded)
        assert ci_ran(pulls[101]) is False
