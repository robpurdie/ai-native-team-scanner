"""v4: the assessment. Teams, enough data, declared involvement, findings.

The level rules are tested in test_v4_levels.py, and signal 6 in test_v4_signal6.py.
"""

from datetime import timedelta

from scanner.models import ObservationWindow
from scanner.v4.assessment import WHOLE_REPOSITORY, assess
from scanner.v4.models import AccountLists, CodeownersSource
from scanner.v4.thresholds import MIN_AGENT_INVOLVED_PRS, MIN_MERGED_PRS
from tests.v4_helpers import NO_CODEOWNERS, NO_LISTS, WINDOW, codeowners, pr, prs

AGENT_LISTS = AccountLists(
    agent_accounts=frozenset({"agent-robpurdie"}), machine_accounts=frozenset({"release-robot"})
)
TRAILER = "Change\n\nCo-Authored-By: Claude <noreply@anthropic.com>"


def run(pulls, source=NO_CODEOWNERS, lists=NO_LISTS):
    return assess("example-org/example-repo", WINDOW, pulls, source, lists)


def window_of(days):
    """A window of this many days, ending where the shared WINDOW ends."""
    return ObservationWindow(
        start_date=WINDOW.end_date - timedelta(days=days), end_date=WINDOW.end_date
    )


def group(result, name):
    return next(g for g in result.groups if g.name == name)


def titles(result):
    return [f.title for f in result.findings]


class TestThresholdsLiveInOnePlace:
    def test_values(self):
        assert MIN_MERGED_PRS.value == 10
        assert MIN_AGENT_INVOLVED_PRS.value == 5

    def test_each_threshold_carries_its_hypothesis(self):
        for threshold in (MIN_MERGED_PRS, MIN_AGENT_INVOLVED_PRS):
            assert threshold.hypothesis and threshold.would_prove_wrong and threshold.question
            assert threshold.source.startswith("SIGNALS.md")


class TestPeopleAndBots:
    def test_bots_machine_and_agent_accounts_are_never_people(self):
        pulls = [
            pr(1, "alice"),
            pr(2, "dependabot[bot]"),
            pr(3, "some-app", is_bot=True),
            pr(4, "release-robot"),
            pr(5, "agent-robpurdie"),
        ]
        result = run(pulls, lists=AGENT_LISTS)
        assert result.people == ["alice"]
        assert result.agents == ["agent-robpurdie"]
        assert result.bots == ["dependabot[bot]", "release-robot", "some-app"]

    def test_unlisted_agent_account_shows_in_people(self):
        result = run([pr(1, "agent-robpurdie")])
        assert "agent-robpurdie" in result.people

    def test_people_and_bots_finding_names_the_people(self):
        result = run([pr(1, "alice"), pr(2, "bob")])
        finding = next(f for f in result.findings if f.title == "Who was counted as people")
        assert "alice" in finding.observation and "bob" in finding.observation
        assert "automation" in finding.question


class TestEnoughData:
    def test_nine_prs_is_not_enough_data(self):
        result = run(prs(9))
        assert group(result, WHOLE_REPOSITORY).enough_data is False
        assert any("Not enough data" in t for t in titles(result))

    def test_ten_prs_is_enough(self):
        result = run(prs(10))
        assert group(result, WHOLE_REPOSITORY).enough_data is True
        assert not any("Not enough data" in t for t in titles(result))

    def test_non_agent_bot_prs_do_not_count_toward_the_minimum(self):
        result = run(prs(9) + prs(5, start=100, author="dependabot[bot]"))
        assert group(result, WHOLE_REPOSITORY).pr_count == 9
        assert group(result, WHOLE_REPOSITORY).enough_data is False
        assert result.bot_pr_count == 5

    def test_agent_account_prs_do_count(self):
        pulls = prs(9) + [pr(50, "agent-robpurdie")]
        result = run(pulls, lists=AGENT_LISTS)
        assert group(result, WHOLE_REPOSITORY).enough_data is True

    def test_bot_prs_are_reported_as_a_separate_observation(self):
        result = run(prs(10) + prs(3, start=100, author="dependabot[bot]"))
        finding = next(f for f in result.findings if f.title == "Pull requests from bots")
        assert "3" in finding.observation

    def test_no_bot_finding_without_bot_prs(self):
        assert "Pull requests from bots" not in titles(run(prs(10)))


class TestDeclaredInvolvement:
    def test_four_agent_involved_prs_gives_delegation_unknown(self):
        result = run(prs(6) + prs(4, start=50, messages=(TRAILER,)))
        g = group(result, WHOLE_REPOSITORY)
        assert g.agent_involved_count == 4
        assert g.delegation_unknown is True
        finding = next(f for f in result.findings if "unknown, not low" in f.title)
        assert "4" in finding.observation

    def test_five_agent_involved_prs_does_not(self):
        result = run(prs(5) + prs(5, start=50, messages=(TRAILER,)))
        assert group(result, WHOLE_REPOSITORY).delegation_unknown is False
        assert not any("unknown, not low" in t for t in titles(result))

    def test_counts_by_reason(self):
        pulls = (
            prs(2, author="agent-robpurdie")
            + prs(1, start=10, messages=(TRAILER,))
            + prs(1, start=20, messages=("Fix with Copilot",))
        )
        g = group(run(pulls, lists=AGENT_LISTS), WHOLE_REPOSITORY)
        assert g.involvement_counts == {
            "agent_author": 2,
            "co_author_trailer": 1,
            "tool_in_subject": 1,
        }


class TestTeamGrouping:
    def test_no_codeowners_gives_one_group_and_the_ownership_question(self):
        result = run(prs(10))
        assert [g.name for g in result.groups] == [WHOLE_REPOSITORY]
        finding = next(f for f in result.findings if f.title == "No declared ownership")
        assert finding.question == "Who looks after the code changed in the 90 days?"

    def test_no_codeowners_question_uses_the_windows_length(self):
        result = assess("example-org/example-repo", window_of(30), prs(10), NO_CODEOWNERS, NO_LISTS)
        finding = next(f for f in result.findings if f.title == "No declared ownership")
        assert finding.question == "Who looks after the code changed in the 30 days?"

    def test_unmatched_files_question_uses_the_windows_length(self):
        source = codeowners("/payments/ @org/payments\n")
        for days in (90, 30):
            result = assess("example-org/example-repo", window_of(days), prs(10), source, NO_LISTS)
            finding = next(f for f in result.findings if f.title == "Code with no declared owner")
            assert finding.question == (
                f"Some of the code changed in the {days} days has no named owner. "
                "Who looks after it?"
            )

    def test_codeowners_naming_several_owners_still_gives_one_team(self):
        # Decision 38: CODEOWNERS shows who looks after code, not who is on a team.
        source = codeowners("* @org/platform\n/payments/ @org/payments\n")
        pulls = prs(3, files=("app.py",)) + prs(2, start=10, files=("payments/x.py",))
        result = run(pulls, source)
        assert [g.name for g in result.groups] == [WHOLE_REPOSITORY]
        assert group(result, WHOLE_REPOSITORY).pr_numbers == [1, 2, 3, 10, 11]

    def test_pr_touching_two_owners_code_counts_once(self):
        source = codeowners("* @org/platform\n/payments/ @org/payments\n")
        result = run([pr(1, files=("app.py", "payments/x.py"))], source)
        assert [g.name for g in result.groups] == [WHOLE_REPOSITORY]
        assert group(result, WHOLE_REPOSITORY).pr_count == 1

    def test_prs_changing_only_unowned_files_count_for_the_whole_repository(self):
        source = codeowners("/payments/ @org/payments\n")
        result = run([pr(1, files=("app.py",))], source)
        assert group(result, WHOLE_REPOSITORY).pr_count == 1

    def test_no_declared_ownership_doesnt_explain_the_team(self):
        # The whole repository is reported because nothing names teams, whatever CODEOWNERS says.
        finding = next(f for f in run(prs(10)).findings if f.title == "No declared ownership")
        assert "one group" not in finding.observation
        assert "has a declared owner" in finding.observation

    def test_more_than_20_percent_unowned_raises_the_question(self):
        source = codeowners("/owned/ @org/a\n")
        files = tuple(f"owned/{i}.py" for i in range(79)) + tuple(f"x/{i}.py" for i in range(21))
        result = run([pr(1, files=files)], source)
        finding = next(f for f in result.findings if f.title == "Code with no declared owner")
        assert "21 of 100" in finding.observation

    def test_exactly_20_percent_unowned_does_not(self):
        source = codeowners("/owned/ @org/a\n")
        files = tuple(f"owned/{i}.py" for i in range(80)) + tuple(f"x/{i}.py" for i in range(20))
        result = run([pr(1, files=files)], source)
        assert "Code with no declared owner" not in titles(result)

    def test_malformed_codeowners_is_reported(self):
        source = codeowners("* @org/platform\n*.py alice\n")
        result = run(prs(10), source)
        finding = next(f for f in result.findings if f.title == "CODEOWNERS lines GitHub ignores")
        assert "line 2" in finding.observation
        assert ".github/CODEOWNERS" in finding.observation

    def test_unreadable_codeowners_is_unknown_not_unowned(self):
        source = CodeownersSource(status="unreadable", error="403 Forbidden")
        result = run(prs(10), source)
        assert [g.name for g in result.groups] == [WHOLE_REPOSITORY]
        assert "No declared ownership" not in titles(result)
        assert any("CODEOWNERS" in item for item in result.cant_see)


class TestFindingsAndLists:
    def test_every_finding_has_all_four_parts(self):
        source = codeowners("*.py alice\n")
        pulls = prs(3) + prs(2, start=100, author="dependabot[bot]")
        for finding in run(pulls, source).findings:
            assert finding.observation and finding.hypothesis
            assert finding.would_prove_wrong and finding.question

    def test_not_yet_checked_lists_unbuilt_work(self):
        result = run(prs(10))
        joined = " ".join(result.not_yet_checked)
        assert "Issues assigned to agents" in joined
        assert "GitHub team membership" in joined
        for number in (3, 7, 9, 11, 12, 13):  # signal 5c is built now (#111)
            assert f"Signal {number}:" in joined

    def test_not_yet_checked_leaves_out_what_is_built(self):
        joined = " ".join(run(prs(10)).not_yet_checked)
        assert "Signal 4:" not in joined
        assert "Signal 5a" not in joined
        assert "Signal 5b" not in joined
        assert "Signal 5c" not in joined
        assert "Signal 6:" not in joined
        assert "Signal 8:" not in joined
        assert "Signal 10:" not in joined
        assert "Levels" not in joined

    def test_cant_see_is_not_the_not_yet_checked_list(self):
        result = run(prs(10))
        assert any("own account" in item for item in result.cant_see)
        assert not set(result.cant_see) & set(result.not_yet_checked)


class TestEmptyWindow:
    def test_no_prs_is_not_enough_data(self):
        result = run([])
        assert [g.name for g in result.groups] == [WHOLE_REPOSITORY]
        assert group(result, WHOLE_REPOSITORY).enough_data is False

    def test_no_prs_with_unreadable_codeowners(self):
        result = run([], CodeownersSource(status="unreadable", error="403"))
        assert [g.name for g in result.groups] == [WHOLE_REPOSITORY]
