"""v4: signal 1, human review of agent work. Detection, assessment, levels, report, record.

For merged PRs authored by an agent account, whether a person's approval stood before the merge.
Approvals by agents, bots and deleted accounts never count. A person's approval stands unless they
later requested changes before the merge; a comment doesn't withdraw it. With fewer than 5
agent-account PRs, or reviews that can't be read, the signal is unknown, never low. Agent work
under a person's own account never counts: a second person's approval on it is only reported.
No network.
"""

from datetime import timedelta

import pytest

from scanner.v4.assessment import NOT_YET_CHECKED, NOT_YET_CHECKED_GROUPS, WHOLE_REPOSITORY, assess
from scanner.v4.detectors import (
    approved_by_other_person,
    changed_after_approval,
    standing_human_approvals,
)
from scanner.v4.models import AccountLists, CiResult, Level, SignalStatus
from scanner.v4.record import build_records
from scanner.v4.record_read import read_records
from scanner.v4.reporter import render
from scanner.v4.thresholds import (
    HUMAN_REVIEW,
    HUMAN_REVIEW_UNKNOWN_QUESTION,
    MIN_AGENT_ACCOUNT_PRS,
    SPOTLIGHT_QUESTION,
)
from tests.v4_helpers import MERGED_AT, NO_CODEOWNERS, WINDOW, assess_teams, pr, prs, review
from tests.v4_old_records import filled_old_record
from tests.v4_record_scenario import fill, save, this_repo

AGENT = "agent-bot"
LISTS = AccountLists(
    agent_accounts=frozenset({AGENT, "copilot"}),
    machine_accounts=frozenset({"release-tool"}),
    configured_agent_accounts=frozenset({AGENT}),
)
TRAILER = "Fix a bug\n\nCo-Authored-By: Claude <noreply@anthropic.com>"
WITH_TESTS = ("src/app.py", "tests/test_app.py")
CHECKED = MERGED_AT - timedelta(minutes=30)
EARLIER = MERGED_AT - timedelta(hours=2)
FINAL = "f" * 40
OLD = "a" * 40
PASSED = (CiResult("check runs", "tests", CHECKED, CHECKED, "success"),)


def agent_pr(number, reviews=(review("alice"),), author=AGENT, **kwargs):
    """A PR from an agent account, with checks read and passed, reviews read."""
    kwargs.setdefault("files", WITH_TESTS)
    kwargs.setdefault("ci_times", (CHECKED,))
    kwargs.setdefault("ci_unread", ())
    kwargs.setdefault("ci_results", PASSED)
    if reviews is not None:
        kwargs["reviews"] = reviews
    return pr(number, author=author, **kwargs)


def agent_prs(count, start=1, **kwargs):
    return [agent_pr(start + i, **kwargs) for i in range(count)]


def mix(approved, total, start=1):
    """`total` agent-account PRs, `approved` of them approved by a person."""
    return agent_prs(approved, start=start) + agent_prs(
        total - approved, start=start + approved, reviews=()
    )


def person_prs(count, start=100, **kwargs):
    """Agent-involved PRs a person opened (an AI co-author trailer), with checks passed."""
    kwargs.setdefault("files", WITH_TESTS)
    return prs(
        count,
        start=start,
        author="bob",
        messages=(TRAILER,),
        ci_times=(CHECKED,),
        ci_unread=(),
        ci_results=PASSED,
        **kwargs,
    )


def run(pulls, lists=LISTS):
    return assess("example-org/example-repo", WINDOW, pulls, NO_CODEOWNERS, lists)


def team(result):
    return result.groups[0]


def signal1(result):
    return next(s for s in team(result).signals if s.key == "1")


def approved(one_pr):
    """Whether signal 1 counts this PR as approved, in a team of 5 such PRs."""
    result = signal1(run([one_pr] + agent_prs(4, start=2)))
    assert result.status is SignalStatus.ASSESSED
    return 1 not in result.without


def section(text, title="Human review of agent work (signal 1)"):
    return text.split(f"## {title}")[1].split("\n## ")[0].split("\n### ")[0]


def saw(text):
    part = section(text)
    return part.split("**What we saw:** ")[1].split("\n\n")[0].replace("\n", " ")


# ---------------------------------------------------------------------------- which approvals count


class TestWhichApprovalsCount:
    def test_a_persons_approval_counts(self):
        assert approved(agent_pr(1, reviews=(review("alice"),)))

    @pytest.mark.parametrize(
        "approver",
        [
            review(AGENT),  # an agent account
            review("copilot"),  # a built-in agent account
            review("dependabot[bot]", is_bot=True),  # a bot
            review("release-tool"),  # a configured machine account
            review("ghost"),  # a deleted account
        ],
    )
    def test_approvals_by_agents_bots_and_deleted_accounts_dont(self, approver):
        assert not approved(agent_pr(1, reviews=(approver,)))

    def test_an_approval_after_the_merge_doesnt(self):
        late = review("alice", submitted_at=MERGED_AT + timedelta(minutes=5))
        assert not approved(agent_pr(1, reviews=(late,)))

    def test_a_dismissed_approval_doesnt(self):
        assert not approved(agent_pr(1, reviews=(review("alice", state="DISMISSED"),)))

    def test_no_approval(self):
        assert not approved(agent_pr(1, reviews=()))
        assert not approved(agent_pr(1, reviews=(review("alice", state="COMMENTED"),)))

    def test_a_pending_review_doesnt(self):
        assert not approved(agent_pr(1, reviews=(review("alice", state="PENDING"),)))


class TestWithdrawnApprovals:
    def reviews(self, *steps):
        """Reviews in order, a minute apart, all before the merge."""
        start = MERGED_AT - timedelta(minutes=len(steps) + 1)
        return tuple(
            review(login, state=state, submitted_at=start + timedelta(minutes=i))
            for i, (login, state) in enumerate(steps)
        )

    def test_changes_requested_later_by_the_same_person_withdraws_it(self):
        steps = self.reviews(("alice", "APPROVED"), ("alice", "CHANGES_REQUESTED"))
        assert not approved(agent_pr(1, reviews=steps))
        assert standing_human_approvals(agent_pr(1, reviews=steps), LISTS) == ()

    def test_another_persons_request_doesnt_withdraw_it(self):
        steps = self.reviews(("alice", "APPROVED"), ("carol", "CHANGES_REQUESTED"))
        assert approved(agent_pr(1, reviews=steps))

    def test_a_later_comment_doesnt_withdraw_it(self):
        steps = self.reviews(("alice", "APPROVED"), ("alice", "COMMENTED"))
        assert approved(agent_pr(1, reviews=steps))

    def test_approved_after_requesting_changes(self):
        steps = self.reviews(("alice", "CHANGES_REQUESTED"), ("alice", "APPROVED"))
        assert approved(agent_pr(1, reviews=steps))

    def test_approved_again_after_withdrawing(self):
        steps = self.reviews(
            ("alice", "APPROVED"), ("alice", "CHANGES_REQUESTED"), ("alice", "APPROVED")
        )
        assert approved(agent_pr(1, reviews=steps))

    def test_one_persons_withdrawal_leaves_anothers_approval(self):
        steps = self.reviews(
            ("carol", "APPROVED"), ("alice", "APPROVED"), ("alice", "CHANGES_REQUESTED")
        )
        assert approved(agent_pr(1, reviews=steps))
        assert [r.reviewer for r in standing_human_approvals(agent_pr(1, reviews=steps), LISTS)]

    def test_a_request_after_the_merge_doesnt_withdraw_it(self):
        steps = (
            review("alice"),
            review("alice", "CHANGES_REQUESTED", submitted_at=MERGED_AT + timedelta(minutes=1)),
        )
        assert approved(agent_pr(1, reviews=steps))


# ---------------------------------------------------------------------------- the reading


class TestReading:
    def test_only_agent_account_prs_count(self):
        result = signal1(run(mix(5, 5) + person_prs(10, reviews=())))
        assert (result.met, result.total) == (5, 5)

    def test_configured_and_built_in_agent_accounts_both_count(self):
        pulls = agent_prs(3) + agent_prs(2, start=4, author="copilot")
        assert (signal1(run(pulls)).met, signal1(run(pulls)).total) == (5, 5)

    def test_lists_the_prs_without_an_approval(self):
        assert signal1(run(mix(6, 10))).without == (7, 8, 9, 10)

    @pytest.mark.parametrize(
        "met,total,level",
        [
            (5, 10, Level.PRACTICING),
            (4, 10, Level.EXPLORING),
            (9, 10, Level.SHARING),
            (8, 9, Level.PRACTICING),
            (0, 5, Level.EXPLORING),
        ],
    )
    def test_threshold_boundaries(self, met, total, level):
        assert signal1(run(mix(met, total))).level is level

    def test_thresholds_from_signals_md(self):
        assert (HUMAN_REVIEW.practicing, HUMAN_REVIEW.sharing) == (0.50, 0.90)
        assert MIN_AGENT_ACCOUNT_PRS == 5


class TestUnknown:
    def test_exactly_5_agent_account_prs_is_assessed(self):
        assert signal1(run(mix(5, 5))).status is SignalStatus.ASSESSED

    def test_4_is_unknown_with_its_reason(self):
        result = signal1(run(mix(4, 4) + person_prs(6)))
        assert result.status is SignalStatus.UNKNOWN and result.level is None
        assert result.reason == "4 PRs from agent accounts, fewer than the 5 needed"

    def test_none_is_unknown(self):
        result = signal1(run(person_prs(10)))
        assert result.status is SignalStatus.UNKNOWN
        assert result.reason == "0 PRs from agent accounts, fewer than the 5 needed"

    def test_unreadable_reviews_make_it_unknown_never_low(self):
        pulls = mix(0, 9) + [agent_pr(10, reviews=None, reviews_unread=True)]
        result = signal1(run(pulls))
        assert result.status is SignalStatus.UNKNOWN and result.met == 0
        assert result.reason == "couldn't read reviews on 1 of 10 PRs from agent accounts"

    def test_counts_agent_account_prs_not_agent_involved_ones(self):
        # 10 agent-involved PRs, enough for the dimension; only 2 from agent accounts.
        group = team(run(mix(2, 2) + person_prs(8)))
        assert signal1(run(mix(2, 2) + person_prs(8))).status is SignalStatus.UNKNOWN
        assert next(s for s in group.signals if s.key == "2").status is SignalStatus.ASSESSED
        assert group.level.delegation is not None

    def test_the_cant_see_list_names_unread_reviews_on_agent_prs(self):
        pulls = mix(5, 5) + [agent_pr(6, reviews=None, reviews_unread=True)]
        line = next(item for item in run(pulls).cant_see if "signal 1" in item)
        assert "1 merged PR from an agent account" in line
        assert "unknown" in line


# ---------------------------------------------------------------------------- changed after it


class TestChangedAfterApproval:
    def test_an_approval_of_an_earlier_commit(self):
        one = agent_pr(1, reviews=(review("alice", commit_id=OLD),), head_sha=FINAL)
        assert changed_after_approval(one, LISTS) is True
        assert approved(one)  # it still counts

    def test_an_approval_of_the_final_commit(self):
        one = agent_pr(1, reviews=(review("alice", commit_id=FINAL),), head_sha=FINAL)
        assert changed_after_approval(one, LISTS) is False

    def test_without_the_commit_the_times_decide(self):
        before = review("alice", submitted_at=CHECKED - timedelta(minutes=5))
        after = review("alice", submitted_at=CHECKED + timedelta(minutes=5))
        assert changed_after_approval(agent_pr(1, reviews=(before,)), LISTS) is True
        assert changed_after_approval(agent_pr(1, reviews=(after,)), LISTS) is False

    def test_neither_known_cant_be_told(self):
        one = agent_pr(1, reviews=(review("alice"),), ci_times=(), head_committed_at=None)
        assert changed_after_approval(one, LISTS) is None


# ---------------------------------------------------------------------------- the second person


class TestSecondPerson:
    def test_someone_other_than_the_author(self):
        assert approved_by_other_person(pr(1, author="bob", reviews=(review("alice"),)), LISTS)

    def test_the_authors_own_approval_doesnt_count(self):
        assert not approved_by_other_person(pr(1, author="bob", reviews=(review("bob"),)), LISTS)

    def test_an_agent_doesnt_count(self):
        assert not approved_by_other_person(pr(1, author="bob", reviews=(review(AGENT),)), LISTS)

    def test_unread_is_unknown(self):
        assert approved_by_other_person(pr(1, author="bob"), LISTS) is None

    def test_person_prs_never_count_toward_the_threshold(self):
        result = signal1(run(mix(5, 5) + person_prs(10, reviews=())))
        assert result.level is Level.SHARING


# ---------------------------------------------------------------------------- levels


class TestLevels:
    def test_below_50_percent_lowers_delegation_to_exploring(self):
        group = team(run(mix(3, 10)))
        assert group.level.delegation is Level.EXPLORING
        assert group.level.engineering is not None

    def test_at_sharing_delegation_is_still_held_at_practicing(self):
        group = team(run(mix(10, 10)))
        assert group.level.delegation is Level.PRACTICING
        assert group.level.delegation_held_back

    def test_unknown_signal_1_counts_neither_way(self):
        group = team(run(mix(2, 2) + person_prs(8, reviews=())))
        assert "1" in group.level.unknown
        assert group.level.delegation is Level.PRACTICING  # from signal 2, capped

    def test_with_checks_unreadable_signal_1_sets_the_level(self):
        pulls = mix(3, 10)
        unread = [
            agent_pr(p.number, reviews=p.reviews, ci_unread=("check runs",), ci_results=())
            for p in pulls
        ]
        group = team(run(unread))
        assert next(s for s in group.signals if s.key == "2").status is SignalStatus.UNKNOWN
        assert group.level.delegation_unknown_reason == ""
        assert group.level.delegation is Level.EXPLORING

    def test_signal_1_is_built(self):
        group = team(run(mix(10, 10)))
        assert "1" in group.level.assessed
        assert "1" not in group.level.not_built


class TestTwoTeams:
    def test_each_team_gets_its_own_reading(self):
        result = assess_teams({"Search": mix(10, 10), "Billing": mix(3, 10, start=11)}, LISTS)
        readings = {g.name: next(s for s in g.signals if s.key == "1") for g in result.groups}
        assert readings["Search"].level is Level.SHARING
        assert (readings["Billing"].met, readings["Billing"].level) == (3, Level.EXPLORING)
        assert readings["Billing"].without == tuple(range(14, 21))


# ---------------------------------------------------------------------------- findings


class TestFinding:
    def finding(self, result, unknown=False):
        title = "Human review of agent work" + (", unknown" if unknown else "")
        return next(f for f in result.findings if f.title == f"{title}: {WHOLE_REPOSITORY}")

    def test_four_parts_counts_and_prs(self):
        finding = self.finding(run(mix(6, 10)))
        assert "6 of 10 PRs from agent accounts" in finding.observation
        assert "#7" in finding.observation and "#10" in finding.observation
        assert finding.hypothesis == HUMAN_REVIEW.hypothesis
        assert finding.would_prove_wrong == HUMAN_REVIEW.would_prove_wrong
        assert finding.question == HUMAN_REVIEW.question

    def test_unknown_finding_asks_the_unknown_question(self):
        finding = self.finding(run(mix(2, 2) + person_prs(8)), unknown=True)
        assert "unknown, not low" in finding.observation
        assert finding.question == HUMAN_REVIEW_UNKNOWN_QUESTION

    def test_no_finding_when_the_dimension_is_unknown(self):
        result = run(mix(4, 4) + prs(10, start=50))
        assert not any(f.title.startswith("Human review") for f in result.findings)


class TestNotYetChecked:
    def test_signal_1_is_not_listed(self):
        assert not any("Signal 1:" in item for item in NOT_YET_CHECKED)
        grouped = [item for _, items in NOT_YET_CHECKED_GROUPS for item in items]
        assert "Human review of agent work (signal 1)" not in grouped

    def test_the_report_says_5_of_9(self):
        """Seven of the nine counting signals are checked now that signal 5c is built (#111)."""
        assert "This version checks 7 of the 9 signals" in render(run(mix(10, 10)))


# ---------------------------------------------------------------------------- the report


class TestReportHealthy:
    def test_whats_working(self):
        text = render(run(mix(10, 10)))
        working = text.split("## ✨ What's working")[1].split("\n## ")[0]
        assert "### Human review of agent work (signal 1)" in working
        assert saw(text) == (
            "a person approved all 10 pull requests from agent accounts before they were merged."
        )
        part = section(text)
        assert "**This team:** all 10. Practicing needs 50%, Sharing needs 90%." in part
        assert "agent work is read and approved by a person before it's merged." in part
        assert "approvals recorded without anyone reading the change" in part
        assert f"💬 **Question:** {SPOTLIGHT_QUESTION}" in part

    def test_it_is_the_first_working_practice_in_where_to_start(self):
        text = render(run(mix(10, 10)))
        assert (
            "3. ✨ **What's working.** A person approved all 10 pull requests from agent "
            "accounts before they were merged." in text
        )


class TestReportBelow:
    def test_3_of_10(self):
        text = render(run(mix(3, 10)))
        row = next(line for line in text.splitlines() if line.startswith("| Whole repository"))
        assert row.split("|")[2].strip() == "Exploring (provisional)"
        assert (
            "2. **Human review of agent work.** A person approved 3 of the 10 pull requests "
            "from agent accounts before they were merged. 💬 " + HUMAN_REVIEW.question in text
        )
        explore = text.split("## 🔍 Questions to explore")[1].split("\n## ✨")[0]
        assert "### Human review of agent work (signal 1)" in explore
        assert saw(text) == (
            "a person approved 3 of the 10 pull requests from agent accounts before they were "
            "merged. The exceptions are #4, #5, #6, #7, #8, #9, #10."
        )
        assert "**This team:** 3 of 10. Practicing needs 50%, Sharing needs 90%." in section(text)

    def test_none_approved_names_them_without_calling_them_exceptions(self):
        text = render(run(mix(0, 10)))
        assert saw(text) == (
            "a person approved none of the 10 pull requests from agent accounts before they were "
            "merged. They are #1, #2, #3, #4, #5, #6, #7, #8, #9, #10."
        )


class TestReportChangedAfterApproval:
    def pulls(self, changed=0, cant_tell=0, total=10, approved_count=10):
        out = []
        for n in range(1, total + 1):
            if n > approved_count:
                out.append(agent_pr(n, reviews=()))
            elif n <= changed:
                out.append(agent_pr(n, reviews=(review("alice", commit_id=OLD),), head_sha=FINAL))
            elif n <= changed + cant_tell:
                out.append(agent_pr(n, ci_times=()))
            else:
                out.append(agent_pr(n, reviews=(review("alice", commit_id=FINAL),), head_sha=FINAL))
        return out

    def test_count_in_the_headline_and_the_prs_listed(self):
        text = render(run(self.pulls(changed=2, approved_count=9)))
        assert saw(text) == (
            "a person approved 9 of the 10 pull requests from agent accounts before they were "
            "merged; 2 of those 9 changed after the last approval. Changed after the last "
            "approval: #1, #2. They still count as approved. The exception, with no approval "
            "from a person, is #10."
        )

    def test_and_in_where_to_start(self):
        text = render(run(self.pulls(changed=2)))
        assert (
            "A person approved all 10 pull requests from agent accounts before they were merged; "
            "2 of those 10 changed after the last approval." in text.split("## 🧠")[0]
        )

    def test_one_changed(self):
        text = render(run(self.pulls(changed=1)))
        assert "; 1 of those 10 changed after the last approval." in saw(text)
        assert "#1. It still counts as approved." in saw(text)

    def test_none_changed_is_left_out(self):
        assert "changed after" not in saw(render(run(self.pulls())))

    def test_changed_and_cant_tell(self):
        text = saw(render(run(self.pulls(changed=6, cant_tell=2))))
        assert (
            "; 6 of those 10 changed after the last approval. Aints can't tell whether 2 "
            "others did." in text
        )
        one = saw(render(run(self.pulls(changed=1, cant_tell=1))))
        assert (
            "; 1 of those 10 changed after the last approval. Aints can't tell whether 1 "
            "other did." in one
        )

    def test_only_cant_tell(self):
        text = saw(render(run(self.pulls(cant_tell=2))))
        assert (
            "before they were merged. Aints can't tell whether 2 of those 10 changed after "
            "the last approval." in text
        )
        one = saw(render(run(self.pulls(cant_tell=1))))
        assert "Aints can't tell whether 1 of those 10 changed after the last approval." in one

    def test_one_approved_pr(self):
        changed = saw(render(run(self.pulls(changed=1, approved_count=1))))
        assert "a person approved 1 of the 10 pull requests" in changed
        assert "; it changed after the last approval." in changed
        cant = saw(render(run(self.pulls(cant_tell=1, approved_count=1))))
        assert "Aints can't tell whether it changed after the last approval." in cant


class TestReportUnknown:
    def test_too_few_agent_account_prs(self):
        text = render(run(mix(2, 2) + person_prs(8, reviews=())))
        explore = text.split("## 🔍 Questions to explore")[1].split("\n## ✨")[0]
        assert "### Human review of agent work (signal 1)" in explore
        assert saw(text).startswith(
            "whether a person approves agent work before it's merged is unknown, not low: 2 pull "
            "requests came from agent accounts in the 90 days, fewer than the 5 needed."
        )
        part = section(text)
        assert "**This team:** unknown, so it counts neither for nor against the team." in part
        assert f"💬 **Question:** {HUMAN_REVIEW_UNKNOWN_QUESTION}" in part

    def test_one_agent_account_pr(self):
        text = render(run(mix(1, 1) + person_prs(9, reviews=())))
        assert "1 pull request came from an agent account in the 90 days" in saw(text)

    def test_reviews_unreadable(self):
        pulls = mix(9, 9) + agent_prs(3, start=10, reviews=None, reviews_unread=True)
        text = render(run(pulls))
        assert saw(text) == (
            "whether a person approves agent work before it's merged is unknown, not low: "
            "reviews couldn't be read on 3 of the 12 pull requests from agent accounts. Reading "
            "them needs permission to read pull requests."
        )
        assert f"💬 **Question:** {HUMAN_REVIEW_UNKNOWN_QUESTION}" in section(text)

    def test_hidden_when_the_whole_dimension_is_unknown(self):
        text = render(run(mix(4, 4) + prs(10, start=50)))
        assert "### Human review of agent work (signal 1)" not in text


class TestReportObservation:
    def text(self, pulls):
        return saw(render(run(mix(10, 10) + pulls)))

    TAIL = (
        "for or against the team here: the author may have checked the agent's work "
        "themselves, and GitHub can't show that."
    )

    def test_as_written(self):
        pulls = person_prs(9, reviews=(review("carol"),)) + person_prs(5, start=200, reviews=())
        assert self.text(pulls).endswith(
            "People also opened 14 pull requests that declare an agent's help, through a "
            "co-author credit or a tool name. Someone other than the author approved 9 of them "
            "before they were merged. None of the 14 count " + self.TAIL
        )

    def test_one_pr(self):
        assert self.text(person_prs(1, reviews=(review("carol"),))).endswith(
            "People also opened 1 pull request that declares an agent's help, through a co-author "
            "credit or a tool name. Someone other than the author approved it before it was "
            "merged. It doesn't count " + self.TAIL
        )

    def test_one_pr_not_approved(self):
        assert "No one other than the author approved it before it was merged." in self.text(
            person_prs(1, reviews=())
        )

    def test_none_approved(self):
        text = self.text(person_prs(3, reviews=(review("bob"),)))
        assert "No one other than the author approved any of them before they were merged." in text
        assert text.endswith("None of the 3 count " + self.TAIL)

    def test_two_prs(self):
        assert self.text(person_prs(2, reviews=())).endswith("Neither of the 2 counts " + self.TAIL)

    def test_unreadable_reviews_give_no_count(self):
        pulls = person_prs(3, reviews=(review("carol"),)) + person_prs(2, start=200)
        text = self.text(pulls)
        assert (
            "Reviews couldn't be read on 2 of them, so how many someone other than the author "
            "approved is unknown." in text
        )
        assert "Someone other than the author approved" not in text

    def test_left_out_without_such_prs(self):
        assert "People also opened" not in self.text([])

    def test_shown_when_signal_1_is_unknown(self):
        text = saw(render(run(mix(2, 2) + person_prs(8, reviews=(review("carol"),)))))
        assert "People also opened 8 pull requests" in text
        assert "Someone other than the author approved 8 of them" in text


# ---------------------------------------------------------------------------- the record


class TestRecord:
    def test_writes_signal_1_as_a_finding(self):
        text = build_records(this_repo(), MERGED_AT)[0][1]
        block = text.split('id = "signal-1"')[1].split("[[finding]]")[0]
        assert 'status = "assessed"' in block
        assert 'level = "sharing"' in block
        assert "met = 10" in block and "total = 10" in block and "not_met = []" in block
        assert "format_version = 3" in text

    def test_writes_meets_sharing_when_unknown(self):
        result = run(mix(2, 2) + person_prs(8))
        text = build_records(result, MERGED_AT)[0][1]
        block = text.split('id = "signal-1"')[1].split("[[finding]]")[0]
        assert 'status = "unknown"' in block
        assert 'meets_sharing = ""' in block

    def test_a_rescan_shows_the_recorded_outcome(self, tmp_path):
        result = this_repo()
        text = fill(build_records(result, MERGED_AT)[0][1], "signal-1", "confirmed", "")
        save(tmp_path / "records", "whole-repository.toml", text)
        report = render(result, recorded=read_records(tmp_path / "records", result))
        part = section(report)
        assert "**Recorded in conversation (December 11, 2026):** confirmed." in part

    @pytest.mark.parametrize("version", [1, 2])
    def test_older_records_still_read(self, tmp_path, version):
        result = this_repo()
        save(tmp_path / "records", "whole-repository.toml", filled_old_record(version))
        recorded = read_records(tmp_path / "records", result)
        assert not any(found == "signal-1" for _, _, found in recorded.unmatched_findings)
        assert "1" not in recorded.teams[0].outcomes
