"""v4: signal 10, review depth relative to size. Line counts, the last change, comments,
the assessment, GitHub data and the report.

A quick approval is a merged PR of 200 lines or more, approved by a person within 10 minutes of
its last change, with no comments from people other than its author. It raises a
Comprehension question only: it never counts toward a level (decision 32).
"""

import re
from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock

import pytest
from github import GithubException

from scanner.v4 import cli
from scanner.v4.assessment import NO_DECLARED_OWNER, NOT_YET_CHECKED, assess
from scanner.v4.config import BUILTIN_SIZE_EXCLUDED_PATTERNS, load_size_excluded_patterns
from scanner.v4.detectors import CI_CLOCK, COMMIT_CLOCK, counted_lines, last_change, review_depth
from scanner.v4.github_source import fetch_merged_prs
from scanner.v4.levels import QUESTION_SIGNALS, question_signal
from scanner.v4.models import (
    COMPREHENSION,
    AccountLists,
    Comment,
    ReviewDepthKind,
    SignalStatus,
    SizeExcludedPatterns,
)
from scanner.v4.reporter import render
from scanner.v4.thresholds import QUICK_APPROVAL_MIN_LINES, QUICK_APPROVAL_MINUTES, REVIEW_DEPTH
from tests.v4_helpers import (
    MERGED_AT,
    NO_CODEOWNERS,
    WINDOW,
    WINDOW_END,
    load_recorded,
    mock_repo,
    pr,
    review,
)

LISTS = AccountLists(
    agent_accounts=frozenset({"agent-robpurdie"}),
    machine_accounts=frozenset({"release-robot"}),
)
PATTERNS = SizeExcludedPatterns(builtin=BUILTIN_SIZE_EXCLUDED_PATTERNS)
LAST = MERGED_AT - timedelta(hours=2)  # the PR's last change: the first check on its final commit
MINUTES = timedelta(minutes=1)
DEFINITION = (
    "200 lines or more, approved within 10 minutes of the last change, with no comments from "
    "people"
)


def comment(login="bob", at=None, kind="line", is_bot=False):
    return Comment(author=login, author_is_bot=is_bot, created_at=at or LAST + MINUTES, kind=kind)


def big(
    number=1,
    author="agent-robpurdie",
    lines=200,
    gap=5 * MINUTES,
    approver="alice",
    approver_is_bot=False,
    extra_reviews=(),
    comments=(),
    comments_unread=None,
    files=None,
    ci_times=None,
    head_committed_at=None,
    files_complete=True,
    title="",
    head_sha="",
    approved_commit=None,
):
    """A merged PR changing `lines` lines, last changed at LAST, approved `gap` later. With
    head_sha and approved_commit, the approval was made on that commit; without, it isn't known.
    """
    file_lines = files or (("src/app.py", lines, 0),)
    reviews = ()
    if approver is not None:
        reviews = (
            review(
                approver,
                is_bot=approver_is_bot,
                submitted_at=LAST + gap,
                commit_id=approved_commit,
            ),
        )
    kwargs = {}
    if comments_unread is not None:
        kwargs["comments_unread"] = comments_unread
    else:
        kwargs["comments"] = comments
    return pr(
        number,
        author,
        files=tuple(path for path, _, _ in file_lines),
        file_lines=file_lines,
        files_complete=files_complete,
        ci_times=(LAST,) if ci_times is None else ci_times,
        ci_unread=(),
        reviews=reviews + tuple(extra_reviews),
        head_committed_at=head_committed_at,
        title=title,
        head_sha=head_sha,
        **kwargs,
    )


FINAL, EARLIER = "f" * 40, "e" * 40  # the PR's final commit, and an earlier one


def kind(pull):
    return review_depth(
        pull, LISTS, PATTERNS, QUICK_APPROVAL_MIN_LINES, QUICK_APPROVAL_MINUTES
    ).kind


def run(pulls, lists=LISTS, size_patterns=None):
    return assess(
        "example-org/example-repo",
        WINDOW,
        pulls,
        NO_CODEOWNERS,
        lists,
        size_patterns=size_patterns,
    )


def team(result):
    return next(g for g in result.groups if g.name == NO_DECLARED_OWNER)


def signal10(result):
    return next(s for s in team(result).signals if s.key == "10")


def mix(quick, slow, start=1):
    """`quick` quick approvals and `slow` reviewed PRs that aren't, numbered from `start`."""
    pulls = [big(start + i) for i in range(quick)]
    pulls += [big(start + quick + i, gap=60 * MINUTES) for i in range(slow)]
    return pulls


def comprehension_saw(text):
    """Signal 10's paragraph in Comprehension's What we saw."""
    section = text.split("## 🧠 Comprehension")[1].split("\n## ")[0]
    lead = "**Quick approvals:**"
    return next(line for line in section.splitlines() if line.startswith(lead))


QUICK_BLOCK = "<summary>Quick approvals (signal 10)</summary>"


def details(text):
    return text.split(QUICK_BLOCK)[1].split("</details>")[0]


class TestThresholds:
    def test_starting_values_from_signals_md(self):
        assert QUICK_APPROVAL_MIN_LINES == 200
        assert QUICK_APPROVAL_MINUTES == 10
        assert REVIEW_DEPTH.value == 0.30
        assert REVIEW_DEPTH.source == "SIGNALS.md, 10. Review depth relative to size"

    def test_signal_10_is_a_comprehension_question(self):
        assert ("10", "Review depth relative to size", COMPREHENSION) in QUESTION_SIGNALS


class TestCountedLines:
    def test_additions_plus_deletions(self):
        pull = pr(file_lines=(("src/a.py", 120, 30), ("src/b.py", 40, 10)))
        assert counted_lines(pull, PATTERNS) == (200, True)

    @pytest.mark.parametrize(
        "path",
        [
            "poetry.lock",
            "web/package-lock.json",
            "pnpm-lock.yaml",
            "go.sum",
            "vendor/lib/x.go",
            "third_party/z.c",
            "node_modules/a/index.js",
            "static/app.min.js",
            "api/service_pb2.py",
            "api/service.pb.go",
            "src/types.generated.ts",
            "tests/__snapshots__/view.snap",
        ],
    )
    def test_generated_lock_and_third_party_files_are_left_out(self, path):
        pull = pr(file_lines=(("src/a.py", 10, 0), (path, 5000, 0)))
        assert counted_lines(pull, PATTERNS) == (10, True)

    def test_configured_patterns_are_left_out_too(self):
        patterns = SizeExcludedPatterns(
            builtin=BUILTIN_SIZE_EXCLUDED_PATTERNS, configured=("gen/",)
        )
        pull = pr(file_lines=(("src/a.py", 10, 0), ("gen/model.py", 900, 0)))
        assert counted_lines(pull, patterns) == (10, True)

    def test_not_read_is_unknown(self):
        assert counted_lines(pr(), PATTERNS) == (None, False)

    def test_a_file_list_cut_short_is_incomplete(self):
        pull = pr(file_lines=(("src/a.py", 10, 0),), files_complete=False)
        assert counted_lines(pull, PATTERNS) == (10, False)


class TestLastChange:
    def test_first_check_on_the_final_commit(self):
        later = LAST + 3 * MINUTES
        pull = pr(ci_times=(later, LAST), ci_unread=(), head_committed_at=LAST - 9 * MINUTES)
        assert last_change(pull) == (LAST, CI_CLOCK)

    def test_checks_after_the_merge_dont_count(self):
        pull = pr(ci_times=(MERGED_AT + MINUTES,), ci_unread=(), head_committed_at=LAST)
        assert last_change(pull) == (LAST, COMMIT_CLOCK)

    def test_falls_back_to_the_commit_date(self):
        pull = pr(ci_times=(), ci_unread=(), head_committed_at=LAST)
        assert last_change(pull) == (LAST, COMMIT_CLOCK)

    def test_neither_is_unknown(self):
        assert last_change(pr(ci_times=(), ci_unread=())) == (None, "")


class TestQuickApproval:
    def test_quick(self):
        assert kind(big()) is ReviewDepthKind.QUICK

    def test_199_lines_is_not_quick_and_200_is(self):
        assert kind(big(lines=199)) is ReviewDepthKind.NOT_QUICK
        assert kind(big(lines=200)) is ReviewDepthKind.QUICK

    def test_excluded_files_dont_count_toward_200(self):
        files = (("src/app.py", 150, 0), ("poetry.lock", 900, 0))
        assert kind(big(files=files)) is ReviewDepthKind.NOT_QUICK

    def test_10_minutes_exactly_is_quick_and_a_second_more_is_not(self):
        assert kind(big(gap=10 * MINUTES)) is ReviewDepthKind.QUICK
        later = 10 * MINUTES + timedelta(seconds=1)
        assert kind(big(gap=later)) is ReviewDepthKind.NOT_QUICK

    def test_approved_at_the_moment_of_the_last_change_is_quick(self):
        assert kind(big(gap=timedelta(0))) is ReviewDepthKind.QUICK

    def test_approved_before_the_last_change(self):
        assert kind(big(gap=-MINUTES)) is ReviewDepthKind.BEFORE_LAST_CHANGE

    def test_approved_before_the_last_change_whatever_its_size(self):
        assert kind(big(lines=10, gap=-MINUTES)) is ReviewDepthKind.BEFORE_LAST_CHANGE

    def test_the_latest_approval_by_a_person_sets_the_clock(self):
        slow = review("carol", submitted_at=LAST + 45 * MINUTES)
        assert kind(big(extra_reviews=(slow,))) is ReviewDepthKind.NOT_QUICK

    def test_an_earlier_approval_before_the_last_change_doesnt_matter(self):
        early = review("carol", submitted_at=LAST - 30 * MINUTES)
        assert kind(big(extra_reviews=(early,))) is ReviewDepthKind.QUICK

    def test_approvals_after_the_merge_dont_count(self):
        late = review("carol", submitted_at=MERGED_AT + MINUTES)
        assert kind(big(extra_reviews=(late,))) is ReviewDepthKind.QUICK

    def test_an_approval_comment_alone_is_still_quick(self):
        # The approval's own text is the sign-off, not a review comment: Review carries no body,
        # and an APPROVED review never counts as a comment.
        assert kind(big(extra_reviews=(review("alice", submitted_at=LAST + MINUTES),))) is (
            ReviewDepthKind.QUICK
        )

    def test_a_line_comment_submitted_with_the_approval_counts(self):
        line = comment("alice", at=LAST + 5 * MINUTES, kind="line")
        assert kind(big(comments=(line,))) is ReviewDepthKind.NOT_QUICK

    def test_a_conversation_comment_counts(self):
        talk = comment("bob", kind="conversation")
        assert kind(big(comments=(talk,))) is ReviewDepthKind.NOT_QUICK

    @pytest.mark.parametrize("state", ["COMMENTED", "CHANGES_REQUESTED"])
    def test_a_comment_or_change_request_review_counts(self, state):
        extra = review("bob", state, submitted_at=LAST + MINUTES)
        assert kind(big(extra_reviews=(extra,))) is ReviewDepthKind.NOT_QUICK

    def test_a_dismissed_review_doesnt_count(self):
        extra = review("bob", "DISMISSED", submitted_at=LAST + MINUTES)
        assert kind(big(extra_reviews=(extra,))) is ReviewDepthKind.QUICK

    def test_the_authors_own_comment_doesnt_count(self):
        own = comment("dave", kind="conversation")
        assert kind(big(author="dave", comments=(own,))) is ReviewDepthKind.QUICK
        own_review = review("Dave", "COMMENTED", submitted_at=LAST + MINUTES)
        assert kind(big(author="dave", extra_reviews=(own_review,))) is ReviewDepthKind.QUICK

    @pytest.mark.parametrize(
        "who",
        [
            comment("renovate[bot]"),
            comment("copilot-pull-request-reviewer", is_bot=True),
            comment("agent-robpurdie"),
            comment("release-robot"),
            comment("ghost"),
        ],
    )
    def test_comments_from_bots_agents_and_deleted_accounts_dont_count(self, who):
        assert kind(big(comments=(who,))) is ReviewDepthKind.QUICK

    def test_a_bot_review_comment_doesnt_count(self):
        bot = review("copilot-pull-request-reviewer", "COMMENTED", is_bot=True)
        assert kind(big(extra_reviews=(bot,))) is ReviewDepthKind.QUICK

    def test_a_comment_after_the_merge_doesnt_count(self):
        late = comment("bob", at=MERGED_AT + MINUTES)
        assert kind(big(comments=(late,))) is ReviewDepthKind.QUICK

    def test_an_agent_accounts_approval_isnt_a_review(self):
        assert kind(big(approver="agent-robpurdie")) is ReviewDepthKind.NOT_REVIEWED

    def test_a_bot_approval_isnt_a_review(self):
        assert kind(big(approver="helper", approver_is_bot=True)) is ReviewDepthKind.NOT_REVIEWED

    def test_no_human_approval_isnt_a_review(self):
        assert kind(big(approver=None)) is ReviewDepthKind.NOT_REVIEWED
        commented = review("bob", "COMMENTED", submitted_at=LAST + MINUTES)
        assert kind(big(approver=None, extra_reviews=(commented,))) is (
            ReviewDepthKind.NOT_REVIEWED
        )

    def test_unreadable_comments_are_unknown_never_no_comments(self):
        reading = review_depth(
            big(comments_unread=True), LISTS, PATTERNS, 200, QUICK_APPROVAL_MINUTES
        )
        assert reading.kind is ReviewDepthKind.UNKNOWN
        assert reading.unread == "comments"

    def test_unreadable_comments_dont_matter_when_a_review_already_commented(self):
        extra = review("bob", "COMMENTED", submitted_at=LAST + MINUTES)
        pull = big(comments_unread=True, extra_reviews=(extra,))
        assert kind(pull) is ReviewDepthKind.NOT_QUICK

    def test_unreadable_comments_dont_matter_on_a_small_or_slow_pr(self):
        assert kind(big(lines=199, comments_unread=True)) is ReviewDepthKind.NOT_QUICK
        assert kind(big(gap=11 * MINUTES, comments_unread=True)) is ReviewDepthKind.NOT_QUICK

    def test_unreadable_reviews_are_unknown(self):
        pull = pr(file_lines=(("src/app.py", 300, 0),), ci_times=(LAST,), ci_unread=())
        reading = review_depth(pull, LISTS, PATTERNS, 200, 10)
        assert reading.kind is ReviewDepthKind.UNKNOWN and reading.unread == "reviews"

    def test_a_file_list_cut_short_under_200_is_unknown(self):
        reading = review_depth(big(lines=150, files_complete=False), LISTS, PATTERNS, 200, 10)
        assert reading.kind is ReviewDepthKind.UNKNOWN and reading.unread == "the file list"

    def test_a_file_list_cut_short_at_200_or_more_still_counts(self):
        assert kind(big(lines=200, files_complete=False)) is ReviewDepthKind.QUICK

    def test_no_last_change_is_unknown(self):
        reading = review_depth(big(ci_times=()), LISTS, PATTERNS, 200, 10)
        assert reading.kind is ReviewDepthKind.UNKNOWN and reading.unread == "the last change"

    def test_the_commit_date_is_used_without_checks(self):
        reading = review_depth(big(ci_times=(), head_committed_at=LAST), LISTS, PATTERNS, 200, 10)
        assert reading.kind is ReviewDepthKind.QUICK and reading.clock == COMMIT_CLOCK

    def test_the_reading_records_lines_minutes_and_clock(self):
        reading = review_depth(big(lines=640, gap=4 * MINUTES), LISTS, PATTERNS, 200, 10)
        assert (reading.number, reading.lines, reading.minutes, reading.clock) == (
            1,
            640,
            4,
            CI_CLOCK,
        )


class TestReviewCommit:
    """Whether an approval is fresh comes from the commit it was made on, when GitHub records it.
    The time comparison is only the fallback.
    """

    def reading(self, pull):
        return review_depth(pull, LISTS, PATTERNS, QUICK_APPROVAL_MIN_LINES, QUICK_APPROVAL_MINUTES)

    def test_fresh_approval_before_ci_started_is_quick_at_0_minutes(self):
        pull = big(gap=-3 * MINUTES, head_sha=FINAL, approved_commit=FINAL)
        reading = self.reading(pull)
        assert reading.kind is ReviewDepthKind.QUICK
        assert reading.minutes == 0
        assert reading.before_checks is True

    def test_fresh_approval_before_ci_started_still_needs_200_lines_and_no_comments(self):
        small = big(lines=199, gap=-3 * MINUTES, head_sha=FINAL, approved_commit=FINAL)
        talk = big(
            gap=-3 * MINUTES,
            head_sha=FINAL,
            approved_commit=FINAL,
            comments=(comment("bob", kind="conversation"),),
        )
        assert self.reading(small).kind is ReviewDepthKind.NOT_QUICK
        assert self.reading(talk).kind is ReviewDepthKind.NOT_QUICK

    def test_fresh_approval_after_ci_started_keeps_its_minutes(self):
        reading = self.reading(big(gap=4 * MINUTES, head_sha=FINAL, approved_commit=FINAL))
        assert reading.kind is ReviewDepthKind.QUICK
        assert reading.minutes == 4 and reading.before_checks is False

    def test_fresh_and_slow_is_not_quick(self):
        pull = big(gap=11 * MINUTES, head_sha=FINAL, approved_commit=FINAL)
        assert self.reading(pull).kind is ReviewDepthKind.NOT_QUICK

    def test_approval_of_an_earlier_commit_is_before_the_last_change(self):
        # Its time is after the first check started, but it approved an earlier version.
        pull = big(gap=4 * MINUTES, head_sha=FINAL, approved_commit=EARLIER)
        reading = self.reading(pull)
        assert reading.kind is ReviewDepthKind.BEFORE_LAST_CHANGE
        assert reading.basis == "commit"

    def test_approval_of_an_earlier_commit_needs_no_last_change(self):
        pull = big(gap=4 * MINUTES, head_sha=FINAL, approved_commit=EARLIER, ci_times=())
        assert self.reading(pull).kind is ReviewDepthKind.BEFORE_LAST_CHANGE

    def test_unknown_commit_falls_back_to_the_time_comparison(self):
        before = self.reading(big(gap=-3 * MINUTES, head_sha=FINAL, approved_commit=None))
        after = self.reading(big(gap=4 * MINUTES, head_sha=FINAL, approved_commit=None))
        assert before.kind is ReviewDepthKind.BEFORE_LAST_CHANGE and before.basis == "time"
        assert after.kind is ReviewDepthKind.QUICK and after.basis == "time"

    def test_unknown_final_commit_falls_back_too(self):
        reading = self.reading(big(gap=-3 * MINUTES, head_sha="", approved_commit=FINAL))
        assert reading.kind is ReviewDepthKind.BEFORE_LAST_CHANGE and reading.basis == "time"

    def test_an_earlier_commit_approval_is_in_neither_count(self):
        pulls = mix(3, 7) + [big(30, gap=4 * MINUTES, head_sha=FINAL, approved_commit=EARLIER)]
        signal = signal10(run(pulls))
        assert (signal.met, signal.total) == (3, 10)

    def test_a_fresh_approval_before_ci_counts_as_reviewed_and_quick(self):
        pulls = mix(3, 7) + [big(30, gap=-3 * MINUTES, head_sha=FINAL, approved_commit=FINAL)]
        signal = signal10(run(pulls))
        assert (signal.met, signal.total) == (4, 11)

    def test_report_says_a_fresh_approval_came_before_the_first_check(self):
        pulls = mix(0, 9, start=2) + [
            big(1, lines=300, gap=-3 * MINUTES, head_sha=FINAL, approved_commit=FINAL)
        ]
        assert (
            "  - #1: 300 lines, approved the final commit before its first check started, "
            "counted as 0 minutes"
        ) in details(render(run(pulls)))

    def test_report_says_an_earlier_commit_was_approved(self):
        pulls = mix(1, 9) + [
            big(30, lines=250, gap=4 * MINUTES, head_sha=FINAL, approved_commit=EARLIER)
        ]
        assert "  - #30: 250 lines, approved an earlier commit, not the final one" in details(
            render(run(pulls))
        )


class TestQuestionSignalAbove:
    def test_raises_only_above_the_value(self):
        at = question_signal("10", 3, 10, REVIEW_DEPTH, raises_above=True)
        above = question_signal("10", 4, 10, REVIEW_DEPTH, raises_above=True)
        assert at.raises_question is False and above.raises_question is True
        assert at.level is None and at.dimension == COMPREHENSION


class TestSignal10:
    def test_counts_quick_approvals_among_reviewed_prs(self):
        signal = signal10(run(mix(4, 6)))
        assert signal.status is SignalStatus.ASSESSED
        assert (signal.met, signal.total) == (4, 10)
        assert signal.raises_question is True

    def test_30_percent_exactly_raises_no_question(self):
        assert signal10(run(mix(3, 7))).raises_question is False

    def test_prs_without_a_human_approval_are_left_out(self):
        pulls = mix(3, 7) + [big(20, approver=None), big(21, approver="agent-robpurdie")]
        signal = signal10(run(pulls))
        assert (signal.met, signal.total) == (3, 10)

    def test_approved_before_the_last_change_is_in_neither_count(self):
        pulls = mix(3, 7) + [big(30, gap=-MINUTES), big(31, lines=20, gap=-MINUTES)]
        signal = signal10(run(pulls))
        assert (signal.met, signal.total) == (3, 10)
        assert signal.raises_question is False
        depth = team(run(pulls)).review_depth
        assert [r.number for r in depth.before_last_change] == [30, 31]

    def test_no_reviewed_prs_is_unknown(self):
        signal = signal10(run([big(1, approver=None), big(2, approver=None)]))
        assert signal.status is SignalStatus.UNKNOWN
        assert signal.reason == "no merged PR was approved by a person"

    def test_only_approvals_before_the_last_change_is_unknown(self):
        signal = signal10(run([big(1, gap=-MINUTES)]))
        assert signal.status is SignalStatus.UNKNOWN
        assert signal.reason == "no merged PR was approved by a person after its last change"

    def test_any_unknown_pr_makes_the_signal_unknown(self):
        pulls = mix(1, 8) + [big(10, comments_unread=True)]
        signal = signal10(run(pulls))
        assert signal.status is SignalStatus.UNKNOWN
        assert signal.reason == "couldn't read comments on 1 of 10 merged PRs"

    def test_unknown_reason_names_each_kind_of_gap(self):
        unread_reviews = pr(40, file_lines=(("a.py", 1, 0),), ci_times=(LAST,), ci_unread=())
        pulls = mix(1, 8) + [big(10, comments_unread=True), unread_reviews]
        assert signal10(run(pulls)).reason == (
            "couldn't read comments on 1 and reviews on 1 of 11 merged PRs"
        )

    def test_never_changes_a_level(self):
        quick, slow = run(mix(10, 0)), run(mix(0, 10))
        assert signal10(quick).raises_question and not signal10(slow).raises_question
        assert team(quick).level == team(slow).level

    def test_the_team_keeps_its_quick_approvals(self):
        depth = team(run(mix(2, 3))).review_depth
        assert [r.number for r in depth.quick] == [1, 2]
        assert depth.reviewed == 5

    def test_configured_exclusions_reach_the_signal(self):
        files = (("src/app.py", 50, 0), ("gen/model.py", 500, 0))
        pulls = [big(1, files=files)]
        patterns = SizeExcludedPatterns(
            builtin=BUILTIN_SIZE_EXCLUDED_PATTERNS, configured=("gen/",)
        )
        assert signal10(run(pulls)).met == 1
        assert signal10(run(pulls, size_patterns=patterns)).met == 0

    def test_no_longer_listed_as_not_yet_checked(self):
        assert not any("Signal 10" in item for item in NOT_YET_CHECKED)


class TestFindings:
    def finding(self, result):
        return next(f for f in result.findings if f.title.startswith("Review depth"))

    def test_raised(self):
        finding = self.finding(run(mix(4, 6)))
        assert finding.title == f"Review depth: {NO_DECLARED_OWNER}"
        assert "4 of 10 merged PRs a person approved were quick approvals (40%)" in (
            finding.observation
        )
        assert "counts toward no level" in finding.observation
        assert finding.hypothesis == REVIEW_DEPTH.hypothesis
        assert finding.would_prove_wrong == REVIEW_DEPTH.would_prove_wrong
        assert finding.question == REVIEW_DEPTH.question

    def test_not_raised(self):
        finding = self.finding(run(mix(3, 7)))
        assert finding.question.startswith("None raised")

    def test_unknown(self):
        finding = self.finding(run([big(1, comments_unread=True)]))
        assert finding.title == f"Review depth, unknown: {NO_DECLARED_OWNER}"
        assert "unknown, not" in finding.observation

    def test_comprehension_finding_has_signal_10_as_context(self):
        result = run(mix(4, 6))
        comprehension = next(f for f in result.findings if f.title.startswith("Comprehension"))
        assert "Signal 10, review depth: 4 of 10 merged PRs a person approved" in (
            comprehension.observation
        )

    def test_cant_see_names_unreadable_comments(self):
        result = run(mix(1, 8) + [big(10, comments_unread=True)])
        assert any(item.startswith("Comments (for signal 10)") for item in result.cant_see)

    def test_cant_see_says_nothing_when_comments_were_read(self):
        assert not any("signal 10" in item for item in run(mix(4, 6)).cant_see)


class TestReport:
    def test_comprehension_says_how_many_were_quick(self):
        assert comprehension_saw(render(run(mix(4, 6)))).endswith(
            f"Of the 10 pull requests a person approved, 4 were quick approvals: {DEFINITION}."
        )

    def test_one_quick(self):
        assert comprehension_saw(render(run(mix(1, 9)))).endswith(
            f"Of the 10 pull requests a person approved, 1 was a quick approval: {DEFINITION}."
        )

    def test_none_quick(self):
        assert comprehension_saw(render(run(mix(0, 10)))).endswith(
            f"None of the 10 pull requests a person approved was a quick approval: {DEFINITION}."
        )

    def test_all_quick(self):
        assert comprehension_saw(render(run(mix(10, 0)))).endswith(
            f"All 10 pull requests a person approved were quick approvals: {DEFINITION}."
        )

    def test_unknown(self):
        line = comprehension_saw(render(run(mix(1, 8) + [big(10, comments_unread=True)])))
        assert line.endswith(
            "Whether large changes were approved without comment is unknown (couldn't read "
            "comments on 1 of 10 merged PRs)."
        )

    def test_no_reviewed_prs(self):
        line = comprehension_saw(render(run([big(i, approver=None) for i in range(1, 11)])))
        assert line.endswith(
            "No pull request in the 90 days was approved by a person, so how closely large "
            "changes were read can't be seen."
        )

    def test_details_list_quick_approvals(self):
        pulls = mix(0, 9, start=2) + [big(1, lines=640, gap=4 * MINUTES, title="feat: Add X")]
        block = details(render(run(pulls)))
        assert "- Quick approvals (1):" in block
        # Every entry uses the same clock, so it's stated once above the list, not on the entry.
        assert "Every time below is measured from the first check on the final commit." in block
        assert "  - #1 (Add X): 640 lines, approved 4 minutes after the last change\n" in block
        assert "- Approved before their last change, left out of both counts: none" in block

    def test_line_counts_of_a_thousand_or_more_have_commas(self):
        pulls = mix(0, 9, start=2) + [big(1, lines=2024, gap=2 * MINUTES)]
        assert "  - #1: 2,024 lines, approved 2 minutes after the last change" in details(
            render(run(pulls))
        )

    def test_details_list_approvals_before_the_last_change(self):
        pulls = mix(1, 9) + [
            big(30, lines=250, gap=-30 * MINUTES, ci_times=(), head_committed_at=LAST)
        ]
        block = details(render(run(pulls)))
        assert "- Approved before their last change, left out of both counts (1):" in block
        assert (
            "  - #30: 250 lines, approved 30 minutes before the last change "
            "(clock: the final commit's date)"
        ) in block

    def test_details_explain_the_method(self):
        block = re.sub(r"\s+", " ", details(render(run(mix(4, 6)))))
        for phrase in (
            "lines added plus lines removed",
            "no person other than its author commented",
            "The text of an approval doesn't count as a comment",
            "the first check started on the final commit",
            "Agents, bots and deleted accounts never count",
        ):
            assert phrase in block, phrase

    def test_durations_read_naturally(self):
        pulls = [
            big(1, gap=timedelta(seconds=20)),
            big(2, gap=10 * MINUTES),
            big(3, gap=-3 * timedelta(hours=1)),
            big(4, gap=-2 * timedelta(days=1)),
        ]
        block = details(render(run(pulls)))
        assert "approved under a minute after the last change" in block
        assert "approved 10 minutes after the last change" in block
        assert "approved 3 hours before the last change" in block
        assert "approved 2 days before the last change" in block

    def test_a_long_list_says_how_many_more(self):
        block = details(render(run(mix(23, 0))))
        assert "- Quick approvals (23):" in block
        assert "  - and 3 more" in block
        assert "#21 " not in block

    def test_a_result_without_size_patterns_lists_none(self):
        result = replace(run(mix(1, 1)), size_patterns=None)
        assert "Left out of the line count" not in render(result)

    def test_file_patterns_list_what_the_line_count_leaves_out(self):
        text = render(run(mix(1, 1)))
        assert "**Left out of the line count (signal 10)**" in text
        assert "`go.sum`" in text.split("**Left out of the line count (signal 10)**")[1]
        assert "`size_excluded_patterns`" in text

    def test_not_in_not_yet_checked(self):
        text = render(run(mix(1, 1)))
        not_yet = text.split("## 🚧 Not yet checked by this version")[1].split("\n## ")[0]
        assert "signal 10" not in not_yet

    def test_what_it_looked_at_includes_comments(self):
        assert "merged pull requests, their reviews, comments and automated checks" in render(
            run(mix(1, 1))
        )


class TestConfig:
    def test_built_in_patterns(self):
        patterns = load_size_excluded_patterns(None)
        assert patterns.builtin == BUILTIN_SIZE_EXCLUDED_PATTERNS and patterns.configured == ()

    def test_from_the_configuration(self, tmp_path):
        path = tmp_path / "aints.toml"
        path.write_text('size_excluded_patterns = ["gen/", "*.pb.ts"]\n')
        assert load_size_excluded_patterns(path).configured == ("gen/", "*.pb.ts")

    def test_must_be_a_list(self, tmp_path):
        path = tmp_path / "aints.toml"
        path.write_text('size_excluded_patterns = "gen/"\n')
        with pytest.raises(ValueError, match="size_excluded_patterns"):
            load_size_excluded_patterns(path)


class TestFetch:
    def recorded(self, lines=200, **extra):
        recorded = load_recorded()
        target = next(p for p in recorded["pulls"] if p["number"] == 101)
        target["files"] = [{"filename": "src/app.py", "additions": lines - 50, "deletions": 50}]
        target.update(extra)
        return recorded, target

    def fetch(self, recorded):
        repo = mock_repo(recorded)
        return repo, {p.number: p for p in fetch_merged_prs(repo, WINDOW)}

    def pull_mock(self, repo, number=101):
        return next(p for p in repo.get_pulls.return_value if p.number == number)

    def test_reads_line_counts(self):
        recorded, _ = self.recorded(lines=250)
        _, pulls = self.fetch(recorded)
        assert pulls[101].file_lines == (("src/app.py", 200, 50),)
        assert pulls[101].lines_unread is False and pulls[101].files_complete is True

    def test_reads_comments_at_200_lines_or_more(self):
        user = {"login": "bob", "type": "User"}
        recorded, _ = self.recorded(
            review_comments=[{"user": user, "created_at": "2026-11-20T08:50:00Z"}],
            issue_comments=[
                {"user": {"login": "renovate[bot]", "type": "Bot"}, "created_at": None},
                {"user": None, "created_at": "2026-11-20T08:51:00Z"},
            ],
        )
        repo, pulls = self.fetch(recorded)
        comments = pulls[101].comments
        assert pulls[101].comments_unread is False
        assert [(c.author, c.author_is_bot, c.kind) for c in comments] == [
            ("bob", False, "line"),
            ("renovate[bot]", True, "conversation"),
            ("ghost", False, "conversation"),
        ]
        self.pull_mock(repo).get_review_comments.assert_called_once_with()
        self.pull_mock(repo).get_issue_comments.assert_called_once_with()

    def test_doesnt_read_comments_under_200_lines(self):
        recorded, _ = self.recorded(lines=199)
        repo, pulls = self.fetch(recorded)
        self.pull_mock(repo).get_review_comments.assert_not_called()
        self.pull_mock(repo).get_issue_comments.assert_not_called()
        assert pulls[101].comments == ()

    @pytest.mark.parametrize("which", ["review_comments", "issue_comments"])
    def test_forbidden_comments_are_unread(self, which):
        recorded, _ = self.recorded(**{which: "forbidden"})
        _, pulls = self.fetch(recorded)
        assert pulls[101].comments_unread is True

    def test_other_errors_are_raised(self):
        recorded, _ = self.recorded()
        repo = mock_repo(recorded)
        self.pull_mock(repo).get_issue_comments.side_effect = GithubException(
            500, {"message": "boom"}, None
        )
        with pytest.raises(GithubException):
            fetch_merged_prs(repo, WINDOW)

    def test_reads_each_reviews_commit_and_the_final_commit(self):
        recorded, target = self.recorded()
        sha = target["head"]["sha"]
        target["reviews"][1]["commit_id"] = sha
        _, pulls = self.fetch(recorded)
        assert pulls[101].head_sha == sha
        assert [r.commit_id for r in pulls[101].reviews] == [None, sha]

    def test_reads_the_final_commits_date(self):
        recorded, target = self.recorded()
        sha = target["head"]["sha"]
        for entry in target["commits"]:
            if entry["sha"] == sha:
                entry["commit"]["committer"] = {"date": "2026-11-20T08:00:00Z"}
        _, pulls = self.fetch(recorded)
        assert pulls[101].head_committed_at.isoformat() == "2026-11-20T08:00:00+00:00"

    def test_a_file_list_at_githubs_limit_is_incomplete(self):
        recorded, target = self.recorded()
        target["files"] = [
            {"filename": f"f{i}.py", "additions": 0, "deletions": 0} for i in range(3000)
        ]
        _, pulls = self.fetch(recorded)
        assert pulls[101].files_complete is False


ROOT = __import__("pathlib").Path(__file__).parent.parent


def flat(text):
    return re.sub(r"\s+", " ", text.replace("**", "")).strip()


class TestDocsAgree:
    signals = flat(
        (ROOT / "SIGNALS.md")
        .read_text(encoding="utf-8")
        .split("### 10. Review depth relative to size")[1]
        .split("\n### ")[0]
    )
    design = (ROOT / "REPORT_DESIGN.md").read_text(encoding="utf-8")

    def test_threshold_texts_are_quoted_from_signals_md(self):
        for text in (
            REVIEW_DEPTH.hypothesis,
            REVIEW_DEPTH.would_prove_wrong,
            REVIEW_DEPTH.question,
        ):
            # SIGNALS.md lowercases the first letter after a label, and ends inside quotes.
            assert flat(text)[1:-1] in self.signals, text

    def test_signals_md_writes_down_the_method(self):
        for rule in (
            "200 lines or more",
            "within 10 minutes",
            "more than 30% of reviewed PRs",
            "neither a quick approval nor a reviewed PR, and is left out of both counts",
            "a person other than the PR's author",
            "The text attached to an approving review doesn't count",
            "Approvals from bots, agent accounts or deleted accounts don't count",
        ):
            assert rule in self.signals, rule

    def test_report_design_has_the_reports_definition(self):
        # The definition is the four bullets that open the section, before the clock line.
        def definition(text):
            bullets = text.split("\n\n")
            return [flat(b) for b in bullets if b.lstrip().startswith("- **")]

        block = definition(self.design.split(QUICK_BLOCK)[1].split("</details>")[0])
        reported = definition(details(render(run(mix(1, 1)))))
        assert len(reported) == 1
        for label in (
            "Which pull requests count:",
            "What makes one quick:",
            "What counts as a comment:",
            "What the clock measures:",
        ):
            assert label in reported[0], label
        assert block == reported

    def test_report_design_has_the_comprehension_sentence(self):
        assert f"quick approvals: {DEFINITION}." in flat(self.design)

    def test_report_design_no_longer_lists_signal_10_as_not_yet_checked(self):
        not_yet = self.design.split("## 🚧 Not yet checked by this version")[1].split("\n## ")[0]
        assert "signal 10" not in not_yet


class TestCli:
    def scan(self, tmp_path, monkeypatch, capsys, text):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        config = tmp_path / "aints.toml"
        config.write_text(text)
        client = Mock()
        client.get_repo.return_value = mock_repo(load_recorded())
        code = cli.main(
            ["example-org/example-repo", "--config", str(config)],
            client_factory=Mock(return_value=client),
            now=WINDOW_END,
        )
        return code, capsys.readouterr()

    def test_config_adds_size_excluded_patterns(self, tmp_path, monkeypatch, capsys):
        code, captured = self.scan(
            tmp_path, monkeypatch, capsys, 'size_excluded_patterns = ["gen/"]\n'
        )
        assert code == 0
        part = captured.out.split("**Left out of the line count (signal 10)**")[1]
        line = next(line for line in part.splitlines() if "From the configuration" in line)
        assert "`gen/`" in line

    def test_bad_size_excluded_patterns_are_an_error(self, tmp_path, monkeypatch, capsys):
        code, captured = self.scan(tmp_path, monkeypatch, capsys, "size_excluded_patterns = 1\n")
        assert code == 2
        assert "size_excluded_patterns" in captured.err
