"""v4: the skeleton markdown report."""

import re

from scanner.v4.assessment import assess
from scanner.v4.config import BUILTIN_TEST_PATTERNS
from scanner.v4.models import AccountLists, Level, TeamLevel, TestFilePatterns
from scanner.v4.reporter import render
from tests.v4_helpers import NO_CODEOWNERS, WINDOW, codeowners, pr, prs

LISTS = AccountLists(
    agent_accounts=frozenset({"agent-robpurdie", "copilot-swe-agent[bot]"}),
    machine_accounts=frozenset({"release-robot"}),
    configured_agent_accounts=frozenset({"agent-robpurdie"}),
)


WITH_TESTS = ("src/app.py", "tests/test_app.py")
UPPER_LIMIT_NOTE = "based on the signals built so far; signals not yet built could lower it"
LEVELS = ("Exploring", "Practicing", "Sharing")


def report(pulls, source=NO_CODEOWNERS, lists=LISTS, patterns=None):
    return render(assess("example-org/example-repo", WINDOW, pulls, source, lists, patterns))


def level_places(text):
    """The places a level is shown: the Level column of the teams table, and each Level line."""
    places = []
    for line in text.splitlines():
        if line.startswith("- **Level:**"):
            places.append(line)
        elif line.startswith("| ") and not line.startswith("| Owner"):
            places.append(line.rstrip(" |").rsplit("|", 1)[-1])
    return places


def mixed_report():
    """Teams at several levels, and one with no level."""
    source = codeowners("/a/ @org/a\n/b/ @org/b\n/c/ @org/c\n")
    pulls = prs(10, files=("a/x.py", "tests/test_x.py"))
    pulls += prs(10, start=100, files=("b/x.py",))
    pulls += prs(3, start=200, files=("c/x.py",))
    return report(pulls, source)


class TestSkeletonReport:
    def test_says_every_level_is_provisional_and_never_confirmed_by_the_scan(self):
        text = report(prs(10))
        assert "Every level in this report is provisional" in text
        assert "the scan never confirms one" in text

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


class TestLevelsAreOnlyEverProvisional:
    """Replaces the skeleton's test that no level is shown: levels now appear, provisional only."""

    def test_every_level_shown_is_marked_provisional(self):
        places = level_places(mixed_report())
        shown = [p for p in places if any(level in p for level in LEVELS)]
        assert len(shown) >= 4  # two teams with a level, each in the table and a Level line
        for place in shown:
            assert re.search(r"\b(Exploring|Practicing|Sharing) \(provisional\)", place), place

    def test_no_level_is_ever_shown_as_confirmed(self):
        text = mixed_report()
        assert not re.search(r"\b(Exploring|Practicing|Sharing)\b[^\n]{0,30}\bconfirmed", text)
        for place in level_places(text):
            assert "confirmed" not in place.lower()

    def test_sharing_is_not_shown_while_counting_signals_are_unbuilt(self):
        text = report(prs(10, files=WITH_TESTS))
        assert not any("Sharing" in place for place in level_places(text))
        assert "Practicing (provisional)" in text

    def test_no_dimension_is_shown_as_sharing_while_signals_are_unbuilt(self):
        text = report(prs(10, files=WITH_TESTS))
        section = text.split("## Levels")[1].split("\n## ")[0]
        team_lines = [line for line in section.splitlines() if line.startswith("- **")]
        assert not any("Sharing" in line for line in team_lines)
        assert "- **Engineering Practices:** Practicing (provisional)." in team_lines

    def test_upper_limit_note_next_to_practicing(self):
        text = report(prs(10, files=WITH_TESTS))
        line = next(line for line in text.splitlines() if line.startswith("- **Level:**"))
        assert "Practicing (provisional)" in line and UPPER_LIMIT_NOTE in line

    def test_no_upper_limit_note_for_exploring(self):
        text = report(prs(10))
        line = next(line for line in text.splitlines() if line.startswith("- **Level:**"))
        assert "Exploring (provisional)" in line
        assert UPPER_LIMIT_NOTE not in text

    def test_not_enough_data_shows_no_level(self):
        text = report(prs(9, files=WITH_TESTS))
        assert all("no level" in place for place in level_places(text))


class TestCountingSignalsInTheReport:
    def test_says_assessed_on_n_of_10_and_names_the_rest(self):
        text = report(prs(10, files=WITH_TESTS))
        assert "assessed on 1 of 10 counting signals" in text.lower()
        section = text.split("## Levels")[1].split("\n## ")[0]
        for name in (
            "1. Human review of agent work",
            "2. Verification of agent work",
            "3. Controls that stop agents weakening checks",
            "4. Agent configuration maintained",
            "5a. CI ran on merged PRs",
            "5b. Checks required before merging",
            "5c. Changes arrive through PRs",
            "7. Tests weakened alongside code",
            "8. Ownership spread",
        ):
            assert name in section

    def test_unknown_signal_6_is_assessed_on_none_and_listed_as_a_question(self):
        text = report(prs(10, files=("README.md",)))
        assert "assessed on 0 of 10 counting signals" in text.lower()
        assert "Unknown, to ask about in the conversation" in text

    def test_says_the_level_rests_on_engineering_practices(self):
        assert "rests on Engineering Practices" in report(prs(10, files=WITH_TESTS))

    def test_signal_6_counts_are_shown(self):
        text = report(prs(8, files=WITH_TESTS) + prs(2, start=50))
        assert "8 of 10" in text and "80%" in text


class TestTestPatternsInTheReport:
    def test_shows_the_built_in_patterns_used(self):
        text = report(prs(10))
        assert "`tests/`" in text and "`*_test.go`" in text

    def test_shows_configured_patterns_as_configured(self):
        patterns = TestFilePatterns(builtin=BUILTIN_TEST_PATTERNS, configured=("*Check.scala",))
        text = report(prs(10), patterns=patterns)
        line = next(line for line in text.splitlines() if "From the configuration" in line)
        assert "`*Check.scala`" in line

    def test_shows_what_counts_as_docs_and_config(self):
        text = report(prs(10))
        assert "`*.md`" in text and "`*.toml`" in text

    def test_says_how_to_fix_missed_test_files(self):
        assert "test_patterns" in report(prs(10))


class TestLevelSectionBranchesSetByHand:
    """Report paths tested by setting a team's level by hand: a known delegation level (the
    assessment produces one once signal 2 is read), and a group with no level (which the
    assessment never produces)."""

    def _result(self):
        return assess("example-org/example-repo", WINDOW, prs(10), NO_CODEOWNERS, LISTS)

    def test_known_delegation_level_is_shown_as_provisional(self):
        result = self._result()
        result.groups[0].level = TeamLevel(
            level=Level.PRACTICING,
            upper_limit=False,
            delegation=Level.PRACTICING,
            engineering=Level.SHARING,
            assessed=("1", "6"),
            unknown=(),
            not_built=(),
        )
        text = render(result)
        assert "- **AI Delegation & Governance:** Practicing (provisional)." in text
        assert "rests on Engineering Practices" not in text

    def test_group_without_a_level_gets_no_level_section(self):
        result = self._result()
        result.groups[0].level = None
        text = render(result)
        section = text.split("## Levels")[1].split("\n## ")[0]
        assert "### " not in section
        assert level_places(text) == [" no level"]
