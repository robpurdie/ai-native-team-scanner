"""v4: signal 2, verification of agent work. Detection, assessment, levels, report. No network.

Only agent-involved PRs count, and only checks on the final commit. Per check (a check run by
name, a commit status by context), the latest run that started at or before the merge decides.
A PR passed if no check failed or was still running at the merge, and at least one passed.
Skipped and neutral results neither pass nor fail. Without permission to read checks, unknown,
never 0%.
"""

from datetime import timedelta

import pytest

from scanner.v4.assessment import NO_DECLARED_OWNER, NOT_YET_CHECKED, assess
from scanner.v4.detectors import checks_passed
from scanner.v4.github_source import fetch_merged_prs
from scanner.v4.levels import team_level, unknown_signal
from scanner.v4.models import CiResult, Level, SignalStatus
from scanner.v4.reporter import render
from scanner.v4.thresholds import MIN_AGENT_INVOLVED_PRS, VERIFICATION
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
EARLIER = MERGED_AT - timedelta(minutes=30)
AFTER = MERGED_AT + timedelta(minutes=10)
CHECK_RUNS = "check runs"
STATUSES = "commit statuses"
TRAILER = "Fix a bug\n\nCo-Authored-By: Claude <noreply@anthropic.com>"
WITH_TESTS = ("src/app.py", "tests/test_app.py")


def check(outcome="success", name="tests", started=EARLIER, completed=BEFORE, source=CHECK_RUNS):
    return CiResult(
        source=source, name=name, started_at=started, completed_at=completed, outcome=outcome
    )


def status(state="success", context="ci/build", created=BEFORE):
    completed = None if state == "pending" else created
    return CiResult(
        source=STATUSES, name=context, started_at=created, completed_at=completed, outcome=state
    )


def passes(*results, unread=()):
    return checks_passed(pr(ci_results=results, ci_unread=unread))


def agent_prs(count, start=1, results=(check(),), unread=(), **kwargs):
    """Agent-involved PRs, with CI read and run (for 5a), changes with tests (for 6)."""
    kwargs.setdefault("files", WITH_TESTS)
    return prs(
        count,
        start=start,
        messages=(TRAILER,),
        ci_times=(BEFORE,),
        ci_unread=unread,
        ci_results=results,
        **kwargs,
    )


def mix(met, total):
    """`total` agent-involved PRs, checks passed on `met` of them."""
    return agent_prs(met) + agent_prs(total - met, start=met + 1, results=(check("failure"),))


def run(pulls):
    return assess("example-org/example-repo", WINDOW, pulls, NO_CODEOWNERS, NO_LISTS)


def team(result):
    return next(g for g in result.groups if g.name == NO_DECLARED_OWNER)


def signal2(result):
    return next(s for s in team(result).signals if s.key == "2")


def finding2(result):
    return next(f for f in result.findings if f.title.startswith("Verification of agent work"))


def has_finding2(result):
    return any(f.title.startswith("Verification of agent work") for f in result.findings)


class TestThreshold:
    def test_starting_values(self):
        assert VERIFICATION.practicing == 0.70
        assert VERIFICATION.sharing == 0.95

    def test_carries_its_hypothesis_from_signals_md(self):
        assert "SIGNALS.md" in VERIFICATION.source and "2" in VERIFICATION.source
        assert "passes automated checks before merging" in VERIFICATION.hypothesis
        assert "outside GitHub" in VERIFICATION.would_prove_wrong
        assert "merged without checks passing" in VERIFICATION.question


class TestChecksPassed:
    def test_every_check_succeeded(self):
        assert passes(check(), check(name="lint")) is True

    @pytest.mark.parametrize(
        "outcome", ["failure", "cancelled", "timed_out", "action_required", "stale"]
    )
    def test_any_failing_outcome_is_not_passed(self, outcome):
        assert passes(check(), check(outcome, name="lint")) is False

    def test_still_running_at_the_merge_is_not_passed(self):
        assert passes(check(), check("", name="lint", completed=None)) is False

    def test_started_before_and_finished_after_the_merge_is_not_passed(self):
        assert passes(check(), check(name="lint", completed=AFTER)) is False

    def test_rerun_after_an_earlier_success_still_running_at_the_merge_is_not_passed(self):
        rerun = check(started=BEFORE, completed=AFTER)
        assert passes(check(), rerun) is False

    def test_a_run_started_after_the_merge_is_ignored(self):
        assert passes(check(), check("failure", started=AFTER, completed=AFTER)) is True

    def test_a_pass_started_after_the_merge_does_not_rescue_a_failure(self):
        failed = check("failure")
        assert passes(failed, check(started=AFTER, completed=AFTER)) is False

    def test_the_latest_run_before_the_merge_decides_a_later_pass(self):
        failed = check("failure", started=EARLIER, completed=EARLIER)
        assert passes(failed, check(started=BEFORE, completed=BEFORE)) is True

    def test_the_latest_run_before_the_merge_decides_a_later_failure(self):
        ok = check(started=EARLIER, completed=EARLIER)
        assert passes(ok, check("failure", started=BEFORE, completed=BEFORE)) is False

    def test_order_received_does_not_matter(self):
        failed = check("failure", started=EARLIER, completed=EARLIER)
        later = check(started=BEFORE, completed=BEFORE)
        assert passes(later, failed) is True

    @pytest.mark.parametrize("outcome", ["skipped", "neutral"])
    def test_only_skipped_or_neutral_is_not_passed(self, outcome):
        assert passes(check(outcome), check(outcome, name="lint")) is False

    def test_skipped_alongside_a_success_passes(self):
        assert passes(check(), check("skipped", name="deploy")) is True

    def test_neutral_does_not_hide_a_failure(self):
        assert passes(check("neutral"), check("failure", name="lint")) is False

    def test_no_checks_at_all_is_not_passed(self):
        assert passes() is False

    def test_a_check_completed_at_the_moment_of_merge_counts(self):
        assert passes(check(completed=MERGED_AT)) is True

    def test_successful_status_passes(self):
        assert passes(status()) is True

    @pytest.mark.parametrize("state", ["failure", "error", "pending"])
    def test_failing_or_pending_status_is_not_passed(self, state):
        assert passes(check(), status(state)) is False

    def test_latest_status_before_the_merge_decides(self):
        assert passes(status("pending", created=EARLIER), status(created=BEFORE)) is True
        assert passes(status(created=EARLIER), status("pending", created=BEFORE)) is False

    def test_statuses_are_kept_apart_by_context(self):
        assert passes(status(), status("failure", context="ci/lint")) is False

    def test_status_created_after_the_merge_is_ignored(self):
        assert passes(status(), status("failure", created=AFTER)) is True

    def test_a_check_run_and_a_status_with_the_same_name_are_kept_apart(self):
        ran = check(name="build", started=EARLIER, completed=EARLIER)
        assert passes(ran, status("failure", context="build", created=BEFORE)) is False
        failed = check("failure", name="build", started=EARLIER, completed=EARLIER)
        assert passes(failed, status(context="build", created=BEFORE)) is False

    def test_unreadable_source_with_nothing_failing_is_unknown(self):
        assert passes(check(), unread=(STATUSES,)) is None
        assert passes(unread=(CHECK_RUNS, STATUSES)) is None

    def test_unreadable_source_with_a_readable_failure_is_not_passed(self):
        assert passes(check("failure"), unread=(STATUSES,)) is False

    def test_unreadable_source_with_a_check_running_at_the_merge_is_not_passed(self):
        assert passes(check(completed=None), unread=(STATUSES,)) is False

    def test_pr_built_without_ci_data_is_unknown(self):
        assert checks_passed(pr()) is None


class TestSignal:
    @pytest.mark.parametrize(
        "met, level",
        [
            (69, Level.EXPLORING),
            (70, Level.PRACTICING),
            (94, Level.PRACTICING),
            (95, Level.SHARING),
        ],
    )
    def test_boundaries(self, met, level):
        result = signal2(run(mix(met, 100)))
        assert result.status is SignalStatus.ASSESSED
        assert (result.met, result.total) == (met, 100)
        assert result.level is level

    def test_only_agent_involved_prs_count(self):
        humans = prs(5, start=100, ci_times=(BEFORE,), ci_unread=(), ci_results=(check("failure"),))
        result = signal2(run(agent_prs(5) + humans))
        assert (result.met, result.total) == (5, 5)

    def test_lists_prs_that_did_not_pass(self):
        assert signal2(run(mix(8, 10))).without == (9, 10)

    def test_fewer_than_the_minimum_agent_involved_prs_is_unknown(self):
        result = signal2(run(agent_prs(MIN_AGENT_INVOLVED_PRS.value - 1) + prs(10, start=100)))
        assert result.status is SignalStatus.UNKNOWN
        assert result.level is None
        assert "fewer than the 5 needed" in result.reason

    def test_the_minimum_agent_involved_prs_is_assessed(self):
        result = signal2(run(agent_prs(MIN_AGENT_INVOLVED_PRS.value) + prs(5, start=100)))
        assert result.status is SignalStatus.ASSESSED

    def test_no_agent_involved_prs_is_unknown(self):
        result = signal2(run(prs(10)))
        assert result.status is SignalStatus.UNKNOWN
        assert "0 agent-involved PRs" in result.reason

    def test_unreadable_checks_make_the_signal_unknown_never_zero(self):
        unread = agent_prs(5, results=(), unread=(CHECK_RUNS, STATUSES))
        result = signal2(run(unread + agent_prs(5, start=6, results=(check("failure"),))))
        assert result.status is SignalStatus.UNKNOWN
        assert result.level is None and result.met == 0 and result.total == 0
        assert "5 of 10" in result.reason

    def test_signal_2_is_no_longer_not_built(self):
        level = team(run(mix(10, 10))).level
        assert "2" in level.assessed
        assert "2" not in level.not_built


class TestDelegationBecomesAssessable:
    def test_enough_agent_prs_with_checks_read_gives_a_delegation_level(self):
        level = team(run(mix(10, 10))).level
        assert level.delegation is Level.PRACTICING  # Sharing, capped: signals 1, 3, 4 not built
        assert level.delegation_unknown_reason == ""

    def test_low_verification_lowers_the_team_level(self):
        level = team(run(mix(5, 10))).level
        assert level.delegation is Level.EXPLORING
        assert level.engineering is Level.PRACTICING
        assert level.level is Level.EXPLORING

    def test_unreadable_checks_leave_delegation_unknown_with_a_precise_reason(self):
        level = team(run(agent_prs(10, results=(), unread=(CHECK_RUNS,)))).level
        assert level.delegation is None
        assert "signal 2 can't be seen" in level.delegation_unknown_reason
        assert "signal 1 is not yet checked by this version" in level.delegation_unknown_reason

    def test_reason_when_signal_2_unknown_and_signal_1_not_built(self):
        result = team_level([unknown_signal("2", "unreadable")], True, 10)
        assert result.delegation_unknown_reason == (
            "signal 2 can't be seen, and signal 1 is not yet checked by this version"
        )


class TestFinding:
    def test_has_all_four_parts_and_lists_prs_that_did_not_pass(self):
        finding = finding2(run(mix(8, 10)))
        assert finding.title == f"Verification of agent work: {NO_DECLARED_OWNER}"
        assert "8 of 10 agent-involved PRs" in finding.observation
        assert "80%" in finding.observation
        assert "#9" in finding.observation and "#10" in finding.observation
        assert finding.hypothesis == VERIFICATION.hypothesis
        assert finding.would_prove_wrong == VERIFICATION.would_prove_wrong
        assert finding.question == VERIFICATION.question

    def test_caveat_about_verification_elsewhere_follows_the_listed_prs(self):
        observation = finding2(run(mix(8, 10))).observation
        assert observation.index("outside GitHub") > observation.index("#9")

    def test_no_list_or_caveat_when_every_pr_passed(self):
        observation = finding2(run(mix(10, 10))).observation
        assert "#" not in observation and "outside GitHub" not in observation

    def test_unknown_finding_says_unknown_not_low(self):
        result = run(agent_prs(10, results=(), unread=(CHECK_RUNS, STATUSES)))
        finding = finding2(result)
        assert finding.title == f"Verification of agent work, unknown: {NO_DECLARED_OWNER}"
        assert "unknown, not low" in finding.observation
        assert "permission to read checks" in finding.observation
        assert finding.question == VERIFICATION.question

    def test_no_finding_below_the_minimum_agent_involved_prs(self):
        assert not has_finding2(run(agent_prs(4) + prs(10, start=100)))

    def test_unreadable_checks_are_listed_as_cant_see_for_both_signals(self):
        result = run(agent_prs(10, results=(), unread=(CHECK_RUNS,)))
        line = next(item for item in result.cant_see if "check runs" in item)
        assert "signals 2 and 5a" in line


class TestNotYetChecked:
    def test_signal_2_is_no_longer_listed(self):
        assert not any("Signal 2" in item for item in NOT_YET_CHECKED)
        assert any("Signal 1: Human review" in item for item in NOT_YET_CHECKED)


class TestReport:
    def row(self, text):
        # The report names the group with no declared owner, in a repository with no
        # CODEOWNERS file, as the whole repository.
        return next(line for line in text.splitlines() if line.startswith("| Whole repository"))

    def cell(self, text, index):
        return [cell.strip() for cell in self.row(text).split("|")][index]

    def delegation_cell(self, text):
        return self.cell(text, 3)

    def test_table_shows_the_provisional_delegation_level(self):
        text = render(run(mix(5, 10)))
        assert self.delegation_cell(text) == "Exploring"
        assert self.cell(text, 2) == "**Exploring** (provisional)"

    def test_table_shows_unknown_when_checks_cannot_be_read(self):
        text = render(run(agent_prs(10, results=(), unread=(CHECK_RUNS, STATUSES))))
        assert self.delegation_cell(text) == "Unknown, not low"

    def test_table_shows_unknown_below_the_minimum(self):
        text = render(run(prs(10)))
        assert self.delegation_cell(text) == "Unknown, not low"

    def test_no_longer_says_delegation_is_not_yet_checked(self):
        assert "enough to assess; not yet checked" not in render(run(mix(10, 10)))


class TestFetch:
    def fetch(self, recorded=None):
        repo = mock_repo(recorded or load_recorded())
        return repo, {p.number: p for p in fetch_merged_prs(repo, WINDOW)}

    def test_reads_check_runs_with_name_outcome_and_times(self):
        _, pulls = self.fetch()
        results = sorted(pulls[101].ci_results, key=lambda r: r.started_at)
        assert [(r.source, r.name, r.outcome) for r in results] == [
            (CHECK_RUNS, "tests", "failure"),
            (CHECK_RUNS, "tests", "success"),
        ]
        assert all(r.completed_at is not None for r in results)

    def test_a_rerun_after_the_merge_does_not_count(self):
        _, pulls = self.fetch()
        assert checks_passed(pulls[101]) is False  # failed before the merge, passed after

    def test_reads_statuses_by_context_and_state(self):
        _, pulls = self.fetch()
        (result,) = pulls[102].ci_results
        assert (result.source, result.name, result.outcome) == (STATUSES, "ci/build", "success")
        assert result.started_at == result.completed_at
        assert checks_passed(pulls[102]) is True

    def test_pending_status_has_not_completed(self):
        recorded = load_recorded()
        target = next(p for p in recorded["pulls"] if p["number"] == 102)
        target["statuses"][0]["state"] = "pending"
        _, pulls = self.fetch(recorded)
        assert pulls[102].ci_results[0].completed_at is None
        assert checks_passed(pulls[102]) is False

    def test_check_run_still_running_has_no_outcome(self):
        recorded = load_recorded()
        target = next(p for p in recorded["pulls"] if p["number"] == 103)
        target["check_runs"][0].update(status="in_progress", conclusion=None, completed_at=None)
        _, pulls = self.fetch(recorded)
        result = pulls[103].ci_results[0]
        assert result.completed_at is None and result.outcome == ""

    def test_no_extra_api_calls(self):
        repo, _ = self.fetch()
        for pull in repo.get_pulls.return_value:
            if pull.merged_at is None or pull.merged_at < WINDOW.start_date:
                continue
            head = next(c for c in pull.get_commits.return_value if c.sha == pull.head.sha)
            head.get_check_runs.assert_called_once_with(filter="all")
            head.get_statuses.assert_called_once_with()
        repo.get_commit.assert_not_called()

    def test_forbidden_source_is_unknown(self):
        recorded = load_recorded()
        target = next(p for p in recorded["pulls"] if p["number"] == 102)
        target["statuses"] = "forbidden"
        target["check_runs"] = "forbidden"
        _, pulls = self.fetch(recorded)
        assert pulls[102].ci_results == ()
        assert checks_passed(pulls[102]) is None
