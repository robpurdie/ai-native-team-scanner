"""v4: the skeleton markdown report."""

import re

from scanner.v4.assessment import assess
from scanner.v4.models import AccountLists
from scanner.v4.reporter import render
from tests.v4_helpers import NO_CODEOWNERS, WINDOW, codeowners, pr, prs

LISTS = AccountLists(
    agent_accounts=frozenset({"agent-robpurdie", "copilot-swe-agent[bot]"}),
    machine_accounts=frozenset({"release-robot"}),
    configured_agent_accounts=frozenset({"agent-robpurdie"}),
)


def report(pulls, source=NO_CODEOWNERS, lists=LISTS):
    return render(assess("example-org/example-repo", WINDOW, pulls, source, lists))


class TestSkeletonReport:
    def test_says_no_level_yet(self):
        assert "No level yet" in report(prs(10))

    def test_never_shows_a_level(self):
        text = report(prs(10) + prs(5, start=50, author="agent-robpurdie"))
        for level in ("Exploring", "Practicing", "Sharing"):
            assert level not in text

    def test_has_the_required_sections(self):
        text = report(prs(10))
        assert "## What this scan can't see" in text
        assert "## Not yet checked by this version" in text
        assert "## Findings" in text

    def test_findings_are_in_four_parts(self):
        text = report(prs(3))
        for part in (
            "**Observation:**",
            "**Hypothesis:**",
            "**What would prove it wrong:**",
            "**Question for the conversation:**",
        ):
            assert part in text

    def test_who_was_counted_lists_names_only(self):
        pulls = prs(3, author="alice") + prs(2, start=10, author="bob")
        pulls += [pr(20, "agent-robpurdie"), pr(21, "dependabot[bot]")]
        text = report(pulls)
        section = text.split("## Who was counted")[1].split("\n## ")[0]
        assert "alice" in section and "bob" in section
        assert "agent-robpurdie" in section and "dependabot[bot]" in section
        # No per-person counts: no number appears next to a name.
        for name in ("alice", "bob"):
            assert not re.search(rf"{re.escape(name)}\W*\(?\d", section)

    def test_unlisted_agent_shows_among_people(self):
        empty = AccountLists(frozenset(), frozenset())
        text = report([pr(1, "agent-robpurdie")], lists=empty)
        people_line = next(
            line for line in text.splitlines() if line.startswith("- **Counted as people:**")
        )
        assert "agent-robpurdie" in people_line

    def test_shows_the_account_lists_it_used(self):
        text = report(prs(10))
        assert "copilot-swe-agent[bot]" in text
        assert "release-robot" in text

    def test_group_table_shows_not_enough_data_and_unknown(self):
        text = report(prs(9))
        assert "not enough data" in text
        assert "unknown, not low" in text

    def test_malformed_codeowners_appears_in_report(self):
        text = report(prs(10), codeowners("*.py alice\n"))
        assert "CODEOWNERS lines GitHub ignores" in text
