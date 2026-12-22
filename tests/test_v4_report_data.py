"""v4: what the assessment gives the report (#45): the anchor PR, PR titles, repository counts,
signal 4's split, where each non-signal finding goes, and the grouped not-yet-checked list.
"""

from dataclasses import replace
from datetime import timedelta

from scanner.v4.assessment import (
    CANT_SEE,
    NOT_BUILT_COUNTING,
    NOT_YET_CHECKED,
    NOT_YET_CHECKED_GROUPS,
    assess,
)
from scanner.v4.config import BUILTIN_AGENT_CONFIG_PATTERNS
from scanner.v4.detectors import changes_only_agent_config
from scanner.v4.levels import COUNTING_SIGNALS
from scanner.v4.models import AccountLists, AgentConfigPatterns, AgentConfigSource
from tests.v4_helpers import MERGED_AT, NO_CODEOWNERS, WINDOW, codeowners, pr, prs

LISTS = AccountLists(
    agent_accounts=frozenset({"agent-robpurdie"}),
    machine_accounts=frozenset(),
)
FOUND = AgentConfigSource(status="found", paths=("AGENTS.md",))


def run(pulls, source=NO_CODEOWNERS, config=None):
    return assess("example-org/example-repo", WINDOW, pulls, source, LISTS, agent_config=config)


def at(number, hours, **kwargs):
    """A PR merged `hours` before the test window's usual merge time."""
    return replace(pr(number, **kwargs), merged_at=MERGED_AT - timedelta(hours=hours))


class TestAnchor:
    def test_the_most_recent_agent_involved_pr(self):
        pulls = [
            at(1, 3, author="agent-robpurdie", title="Older agent work"),
            at(2, 2, author="agent-robpurdie", title="Newer agent work"),
            at(3, 1, author="alice", title="Newest, by a person"),
        ]
        group = run(pulls).groups[0]
        assert group.anchor.number == 2 and group.anchor_agent is True

    def test_without_agent_work_the_most_recent_pr(self):
        group = run([at(1, 2), at(2, 1)]).groups[0]
        assert group.anchor.number == 2 and group.anchor_agent is False

    def test_no_prs_no_anchor(self):
        assert run([]).groups[0].anchor is None


class TestRepositoryFacts:
    def test_pr_titles_by_number(self):
        result = run([pr(1, title="One"), pr(2, title="Two")])
        assert result.pr_titles == {1: "One", 2: "Two"}

    def test_counts_merged_and_agent_involved_prs_once_each(self):
        source = codeowners("/a/ @org/a\n/b/ @org/b\n")
        pulls = [pr(1, "agent-robpurdie", files=("a/x.py", "b/x.py")), pr(2, files=("a/y.py",))]
        result = run(pulls, source)
        assert result.merged_pr_count == 2
        assert result.agent_involved_pr_count == 1

    def test_bot_prs_are_left_out_of_the_counts(self):
        result = run([pr(1), pr(2, "dependabot[bot]")])
        assert result.merged_pr_count == 1


class TestChangesOnlyAgentConfig:
    PATTERNS = AgentConfigPatterns(builtin=BUILTIN_AGENT_CONFIG_PATTERNS)

    def test_only_agent_configuration(self):
        assert changes_only_agent_config(pr(files=("AGENTS.md", "CLAUDE.md")), self.PATTERNS)

    def test_alongside_other_work(self):
        assert not changes_only_agent_config(pr(files=("AGENTS.md", "a.py")), self.PATTERNS)

    def test_no_files_is_not_only_agent_configuration(self):
        assert not changes_only_agent_config(pr(files=()), self.PATTERNS)


class TestSignal4Split:
    def test_counts_prs_that_changed_only_agent_configuration(self):
        pulls = [
            pr(1, files=("AGENTS.md",), reviews=()),
            pr(2, files=("AGENTS.md", "src/app.py"), reviews=()),
            pr(3, files=(".claude/settings.json", "CLAUDE.md"), reviews=()),
        ]
        reading = run(pulls, config=FOUND).agent_config
        assert reading.pr_numbers == (1, 2, 3)
        assert reading.only_config == 2


class TestFindingKeys:
    def test_non_signal_findings_say_where_they_go(self):
        source = codeowners("*.py alice\n")
        pulls = prs(3) + [pr(9, "dependabot[bot]")]
        keys = {f.title: f.key for f in run(pulls, source).findings}
        assert keys["Who was counted as people"] == "people"
        assert keys["Pull requests from bots"] == "bots"
        assert keys["CODEOWNERS lines GitHub ignores"] == "ownership"
        assert any(k == "enough-data" for k in keys.values())

    def test_no_declared_ownership_and_unowned_code_are_ownership(self):
        assert run(prs(10)).findings[1].key == "ownership"
        source = codeowners("/a/ @org/a\n")
        result = run(prs(10, files=("b/x.py",)), source)
        unowned = next(f for f in result.findings if f.title == "Code with no declared owner")
        assert unowned.key == "ownership"

    def test_delegation_unknown(self):
        finding = next(f for f in run(prs(10)).findings if f.title.startswith("AI Delegation"))
        assert finding.key == "delegation-unknown"


class TestNotYetCheckedGroups:
    def test_groups_from_the_design(self):
        assert [title for title, _ in NOT_YET_CHECKED_GROUPS] == [
            "Signals that count toward a level",
            "Signals that raise Comprehension questions",
            "Other questions",
            "Also not yet built",
        ]
        counting = NOT_YET_CHECKED_GROUPS[0][1]
        assert counting[0] == "Controls that stop agents weakening checks (signal 3)"
        # Signal 5c is built now (#111), so 7 is the last unbuilt Engineering Practices signal.
        assert "Changes arrive through pull requests (signal 5c)" not in counting
        assert "Tests weakened alongside code (signal 7)" in counting

    def test_every_unbuilt_signal_in_the_list_is_in_a_group(self):
        grouped = " ".join(item for _, items in NOT_YET_CHECKED_GROUPS for item in items)
        for item in NOT_YET_CHECKED:
            if item.startswith("Signal "):
                key = item.split(":")[0].removeprefix("Signal ")
                assert f"(signal {key})" in grouped, item

    def test_counting_signals_not_built_are_known(self):
        keys = {key for key, _, _ in COUNTING_SIGNALS}
        assert set(NOT_BUILT_COUNTING) < keys
        assert NOT_BUILT_COUNTING == ("3", "7")


class TestCantSee:
    def test_understanding_itself(self):
        assert any(item.startswith("Understanding itself") for item in CANT_SEE)
