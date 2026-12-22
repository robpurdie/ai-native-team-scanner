"""v4: the markdown report, as REPORT_DESIGN.md lays it out."""

import re
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from scanner.models import ObservationWindow
from scanner.v4.assessment import assess
from scanner.v4.config import BUILTIN_TEST_PATTERNS
from scanner.v4.models import (
    AccountLists,
    AgentConfigSource,
    CodeownersSource,
    Level,
    SignalStatus,
    TeamLevel,
    TeamSource,
    TestFilePatterns,
)
from scanner.v4.reporter import display_title, render
from scanner.v4.thresholds import (
    AGENT_CONFIG_ONE_PERSON,
    AGENT_CONFIG_OUTSIDE,
    CI_RAN,
    MIN_AGENT_INVOLVED_PRS,
    MIN_MERGED_PRS,
    SPOTLIGHT_QUESTION,
)
from tests.v4_helpers import (
    MERGED_AT,
    NO_CODEOWNERS,
    WINDOW,
    assess_teams,
    codeowners,
    pr,
    prs,
    review,
)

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


def glance_rows(text):
    """The team rows of the At a glance table, and never a row of any other table: the report
    also has a table of Comprehension's layers.
    """
    return table_rows(text)[1:]


def level_places(text):
    """The places a team's levels are shown: the Delegation and Engineering cells of the At a
    glance table, each team's two in turn. There is no overall level (decision 36).
    """
    return [cell for row in glance_rows(text) for cell in cells(row)[1:3]]


def mixed_report():
    """Teams at several levels, and one with no level."""
    tested = prs(10, files=("a/x.py", "tests/test_x.py"))
    teams = {
        "@org/a": tested,
        "@org/b": prs(10, start=100, files=("b/x.py",)),
        "@org/c": prs(3, start=200, files=("c/x.py",)),
        "@org/tests": tested,
    }
    return render(assess_teams(teams, LISTS))


class TestSkeletonReport:
    def test_says_every_level_is_provisional_and_never_confirmed_by_the_scan(self):
        text = report(prs(10))
        assert "Everything here is provisional." in text
        assert "The scan never confirms a level" in text

    def test_has_the_required_sections(self):
        text = report(prs(10))
        for heading in (
            "## At a glance",
            "## 💬 Where to start the conversation",
            "## 🧠 Comprehension",
            "## 🔍 Questions to explore",
            "## ✨ What's working",
            "## 🌫️ What this scan can't see",
            "## 🚧 Not yet checked by this version",
            "## How this scan works",
        ):
            assert heading in text

    def test_findings_are_in_four_parts(self):
        text = report(prs(10, files=WITH_TESTS))
        for part in (
            "**What we saw:**",
            "**What it might mean:**",
            "**What would prove it wrong:**",
            "💬 **Question:**",
        ):
            assert part in text

    def test_who_was_counted_lists_names_only(self):
        pulls = prs(3, author="alice") + prs(2, start=10, author="bob")
        pulls += [pr(20, "agent-robpurdie"), pr(21, "dependabot[bot]")]
        text = report(pulls)
        section = text.split("<summary>Who was counted</summary>")[1].split("</details>")[0]
        assert "alice" in section and "bob" in section
        assert "agent-robpurdie" in section and "dependabot[bot]" in section
        # No per-person counts: no number appears next to a name.
        for name in ("alice", "bob"):
            assert not re.search(rf"{re.escape(name)}\W*\(?\d", section)

    def test_unlisted_agent_shows_among_people(self):
        empty = AccountLists(frozenset(), frozenset())
        text = report([pr(1, "agent-robpurdie")], lists=empty)
        people_line = next(line for line in text.splitlines() if line.startswith("- People:"))
        assert "agent-robpurdie" in people_line

    def test_shows_the_account_lists_it_used(self):
        text = report(prs(10))
        assert "copilot-swe-agent[bot]" in text
        assert "release-robot" in text

    def test_group_table_shows_not_enough_data_and_unknown(self):
        assert level_places(report(prs(9))) == ["Not enough data", "Not enough data"]
        delegation = cells(glance_rows(report(prs(10)))[0])[1]
        assert delegation == "Unknown, not low"

    def test_malformed_codeowners_appears_in_report(self):
        text = report(prs(10), codeowners("*.py alice\n"))
        assert "CODEOWNERS lines GitHub ignores" in text


class TestLevelsAreOnlyEverProvisional:
    """Replaces the skeleton's test that no level is shown: levels now appear, provisional only."""

    def test_every_level_shown_is_marked_provisional(self):
        places = level_places(mixed_report())
        shown = [p for p in places if any(level in p for level in LEVELS)]
        # Three teams with an Engineering level (@org/a, @org/b and @org/tests), one
        # without; no team's delegation is known.
        assert len(shown) == 3
        for place in shown:
            # 🚧 marks a level held at Practicing only by signals not built yet.
            assert re.fullmatch(r"(Exploring|Practicing|Sharing)( 🚧)? \(provisional\)", place)

    def test_no_level_is_ever_shown_as_confirmed(self):
        # "To be confirmed in conversation" is Comprehension's state, not a level.
        text = mixed_report().replace("To be confirmed in conversation", "")
        assert not re.search(r"\b(Exploring|Practicing|Sharing)\b[^\n]{0,30}\bconfirmed", text)
        for place in level_places(text):
            assert "confirmed" not in place.lower()

    def test_sharing_is_not_shown_while_counting_signals_are_unbuilt(self):
        text = report(prs(10, files=WITH_TESTS))
        assert not any("Sharing" in place for place in level_places(text))
        assert level_places(text) == ["Unknown, not low", "Practicing 🚧 (provisional)"]

    def test_no_dimension_is_shown_as_sharing_while_signals_are_unbuilt(self):
        text = report(prs(10, files=WITH_TESTS))
        row = cells(glance_rows(text)[0])
        assert not any("Sharing" in cell for cell in row[1:3])
        assert row[2] == "Practicing 🚧 (provisional)"

    def test_callout_says_no_level_can_be_sharing_while_signals_are_unbuilt(self):
        text = report(prs(10, files=WITH_TESTS))
        assert (
            "This version checks 7 of the 9 signals that count toward a level, so no level can "
            "be Sharing yet. As more are built, a level may go down, or rise from Practicing to "
            "Sharing." in text
        )

    def test_no_upper_limit_note_for_exploring(self):
        text = report(prs(10))
        assert level_places(text) == ["Unknown, not low", "Exploring (provisional)"]
        assert UPPER_LIMIT_NOTE not in text

    def test_not_enough_data_shows_no_level(self):
        text = report(prs(9, files=WITH_TESTS))
        assert level_places(text) == ["Not enough data", "Not enough data"]


class TestCountingSignalsInTheReport:
    def test_says_it_checks_4_of_9_and_names_the_rest(self):
        text = report(prs(10, files=WITH_TESTS))
        assert "This version checks 7 of the 9 signals that count toward a level" in text
        section = text.split("## 🚧 Not yet checked by this version")[1].split("\n## ")[0]
        for name in (
            "Controls that stop agents weakening checks (signal 3)",
            "Tests weakened alongside code (signal 7)",
        ):
            assert name in section
        assert "Checks required before merging (signal 5b)" not in section
        assert "### Checks required before merging (signal 5b)" in text
        # Signal 5c is built now (#111): reported, not listed as not yet checked.
        assert "Changes arrive through pull requests (signal 5c)" not in section
        assert "### Changes arrive through pull requests (signal 5c)" in text
        explore = text.split("## 🔍 Questions to explore")[1].split("\n## ")[0]
        for name in (
            "### Agent instructions kept up to date (signal 4)",
            "### Checks run on every change (signal 5a)",
        ):
            assert name in explore
        assert "### Changes arrive with tests (signal 6)" in text

    def test_unknown_signal_6_is_listed_as_a_question(self):
        text = report(prs(10, files=("README.md",)))
        explore = text.split("## 🔍 Questions to explore")[1].split("\n## ")[0]
        block = explore.split("### Changes arrive with tests (signal 6)")[1].split("\n### ")[0]
        assert "unknown" in block
        assert "**This team:** unknown, so it counts neither for nor against the team." in block

    def test_says_engineering_practices_stands_on_its_own(self):
        # Decision 36: no overall level for an unknown AI Delegation & Governance to leave
        # resting on Engineering Practices.
        text = report(prs(10, files=WITH_TESTS))
        assert "Engineering Practices' level stands on its own." in text
        assert "rests on" not in text

    def test_signal_6_counts_are_shown(self):
        text = report(prs(8, files=WITH_TESTS) + prs(2, start=50))
        assert "**This team:** 8 of 10." in text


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
            delegation=Level.PRACTICING,
            engineering=Level.SHARING,
            assessed=("1", "6"),
            unknown=(),
            not_built=(),
        )
        text = render(result)
        row = cells(glance_rows(text)[0])
        assert row[1:3] == ["Practicing (provisional)", "Sharing (provisional)"]
        assert "stands on its own" not in text
        assert "rests on" not in text

    def test_group_without_a_level_gets_no_level(self):
        result = self._result()
        result.groups[0].level = None
        text = render(result)
        assert level_places(text) == ["No level", "No level"]

    def _sharing(self, unknown, delegation=Level.SHARING):
        result = self._result()
        result.groups[0].level = TeamLevel(
            delegation=delegation,
            engineering=Level.SHARING,
            assessed=("1", "6"),
            unknown=unknown,
            not_built=(),
        )
        return render(result)

    def _confirm_lines(self, text):
        return [line for line in text.splitlines() if "Sharing can be confirmed" in line]

    def test_each_sharing_dimension_lists_its_own_unknowns(self):
        # Decision 37: a dimension's Sharing waits on its own unknowns; Comprehension doesn't
        # gate it.
        text = self._sharing(unknown=("3", "5b", "7"))
        assert self._confirm_lines(text) == [
            "- **Before AI Delegation & Governance's Sharing can be confirmed:** Controls that "
            "stop agents weakening checks (signal 3).",
            "- **Before Engineering Practices' Sharing can be confirmed:** Checks required "
            "before merging (signal 5b); Tests weakened alongside code (signal 7).",
        ]
        assert level_places(text) == ["Sharing (provisional)", "Sharing (provisional)"]

    def test_comprehension_never_gates_a_dimensions_sharing(self):
        for text in (self._sharing(unknown=()), self._sharing(unknown=("5b",))):
            for line in self._confirm_lines(text):
                assert "Comprehension" not in line

    def test_a_sharing_dimension_with_nothing_unknown_has_no_line(self):
        assert self._confirm_lines(self._sharing(unknown=())) == []

    def test_only_the_dimension_at_sharing_gets_a_line(self):
        text = self._sharing(unknown=("3", "5b"), delegation=Level.PRACTICING)
        assert self._confirm_lines(text) == [
            "- **Before Engineering Practices' Sharing can be confirmed:** Checks required "
            "before merging (signal 5b).",
        ]

    def test_no_confirmation_line_below_sharing(self):
        assert "Sharing can be confirmed" not in report(prs(10, files=WITH_TESTS))


def table_rows(text):
    """The At a glance table: its header row, then one row per team (the separator row, which
    starts with "|-", is left out).
    """
    lines = text.split("## At a glance")[1].split("\n## ")[0].splitlines()
    return [line for line in lines if line.startswith("| ")]


def cells(row):
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


class TestComprehensionInTheReport:
    """Decision 32: Comprehension sits beside the other two dimensions, always as to be
    confirmed in conversation, never as a level."""

    def test_table_has_a_comprehension_column_beside_the_other_dimensions(self):
        header = cells(table_rows(mixed_report())[0])
        assert header == ["Team", "Delegation", "Engineering", "Comprehension"]

    def test_every_team_row_shows_comprehension_to_be_confirmed(self):
        teams = glance_rows(mixed_report())
        assert len(teams) >= 3
        for row in teams:
            assert cells(row)[-1] == "To be confirmed in conversation"

    def test_no_comprehension_level_anywhere(self):
        for text in (mixed_report(), report(prs(10, files=WITH_TESTS)), report(prs(3))):
            assert not re.search(r"Comprehension\W{0,8}(Exploring|Practicing|Sharing)", text)

    def test_levels_intro_describes_a_profile(self):
        # Decision 36: a level on each dimension, no overall level, and Comprehension never
        # lowers the other two.
        text = report(prs(10))
        intro = text.split("<summary>How levels are determined</summary>")[1]
        intro = flat(intro.split("</details>")[0])
        assert (
            "Each team gets a level on each of three dimensions: AI Delegation & Governance, "
            "Engineering Practices and Comprehension. There's no overall level." in intro
        )
        assert "Comprehension is set only in conversation, and it never lowers the other two." in (
            intro
        )
        assert "lowest of the three" not in intro
        assert "lower of" not in intro

    def test_each_team_has_a_comprehension_section(self):
        text = mixed_report()
        teams = glance_rows(text)
        sections = text.split("### 🧠 Comprehension")[1:]
        assert len(teams) == 4
        assert len(sections) == len(teams)
        for section in sections:
            assert section.startswith(
                "\n\nTo be confirmed in conversation. The scan never sets it, and until then it "
                "counts neither for nor against the team."
            )

    def comprehension_saw(self, pulls):
        """Signal 8's paragraph, then signal 10's, from Comprehension's What we saw, without their
        lead-ins, joined by a space.
        """
        section = report(pulls).split("## 🧠 Comprehension")[1].split("\n## ")[0]
        leads = ("**People per area:** ", "**Quick approvals:** ")
        paragraphs = [
            line.removeprefix(lead)
            for lead in leads
            for line in section.splitlines()
            if line.startswith(lead)
        ]
        assert len(paragraphs) == 2
        return " ".join(paragraphs)

    def test_comprehension_says_what_signal_8_found(self):
        pulls = [pr(i, "alice", files=(f"a{i}/x.py",), reviews=()) for i in range(1, 11)]
        # Signal 8's sentence, then signal 10's (here, nobody approved anything).
        assert self.comprehension_saw(pulls).endswith(
            "Every area of the code changed in the 90 days had one person working on it: none "
            "of the 10 areas had two or more. No pull request in the 90 days was approved by a "
            "person, so how closely large changes were read can't be seen."
        )

    def test_comprehension_says_when_every_area_had_two_people(self):
        pulls = [
            pr(i, "alice", files=(f"a{i}/x.py",), reviews=(review("bob"),)) for i in range(1, 11)
        ]
        # Signal 8's sentence, then signal 10's (here, these PRs carry no time for a last change).
        assert self.comprehension_saw(pulls).endswith(
            "All 10 areas of the code changed in the 90 days had two or more people working on "
            "them. Whether large changes were approved without comment is unknown (couldn't read "
            "the last change on 10 of 10 merged PRs)."
        )

    def test_comprehension_says_when_signal_8_is_unknown(self):
        line = self.comprehension_saw(prs(10))
        assert "How many people worked on each area of the code is unknown" in line
        assert "couldn't read reviews" in line

    def test_signal_8_is_not_among_the_counting_signals(self):
        pulls = [pr(i, "alice", files=(f"a{i}/x.py",), reviews=()) for i in range(1, 11)]
        text = report(pulls)
        assert "(signal 8)" not in text.split("## How this scan works")[0]
        assert "<summary>People per area (signal 8)</summary>" in text


# ---------------------------------------------------------------------------- the design (#45)

CHECKED = (MERGED_AT - timedelta(hours=1),)


def checked_prs(count, start=1, **kwargs):
    """PRs whose CI was read and ran, each with a title."""
    return [
        pr(n, files=WITH_TESTS, ci_times=CHECKED, ci_unread=(), title=f"Change {n}", **kwargs)
        for n in range(start, start + count)
    ]


def part(text, heading):
    """A section of the report, from its heading to the next heading at the same level."""
    level = heading.split(" ")[0]
    return text.split(heading)[1].split(f"\n{level} ")[0]


def where_to_start_items(text):
    section = part(text, "## 💬 Where to start the conversation")
    return [line for line in section.splitlines() if re.match(r"\d\. ", line)]


class TestTheDesign:
    def test_sections_come_in_the_designs_order(self):
        text = report(prs(10, files=WITH_TESTS))
        headings = [
            "## At a glance",
            "## 💬 Where to start the conversation",
            "## 🧠 Comprehension",
            "## 🔍 Questions to explore",
            "## ✨ What's working",
            "## 🌫️ What this scan can't see",
            "## 🚧 Not yet checked by this version",
            "## How this scan works",
            "<summary>Who was counted</summary>",
            "<summary>How teams were found</summary>",
            "<summary>People per area (signal 8)</summary>",
            "<summary>How levels are determined</summary>",
            "<summary>File patterns used</summary>",
        ]
        places = [text.index(h) for h in headings]
        assert places == sorted(places)

    def test_the_window_is_spelled_out(self):
        assert (
            "the last 90 days of work in this repository (September 13 to December 12, 2026)"
            in (report(prs(10)))
        )

    def test_the_spotlight_question_is_asked_only_of_what_is_working(self):
        text = report(checked_prs(9) + [pr(10, ci_times=(), ci_unread=())])
        assert SPOTLIGHT_QUESTION in part(text, "## ✨ What's working")
        assert SPOTLIGHT_QUESTION not in part(text, "## 🔍 Questions to explore")
        assert SPOTLIGHT_QUESTION in where_to_start_items(text)[-1]
        assert where_to_start_items(text)[-1].startswith("3. ✨ **What's working.**")

    def test_what_is_working_invites_rather_than_claims(self):
        # Decision 29: no unsupported claim that working practices are the ones others learn from.
        # Decision 37: a practice is put forward to other teams only once Comprehension is set
        # and isn't Exploring, which the scan can't know.
        new = (
            "Where the bar for Sharing is met. Worth asking how each practice works. A practice "
            "is put forward for other teams to learn from only once Comprehension has been set in "
            "conversation and isn't Exploring."
        )
        section = flat(part(report(checked_prs(10)), "## ✨ What's working"))
        assert new in section
        assert new in flat(REPORT_DESIGN)
        for old in ("keep working are the ones", "other teams may be able to learn"):
            assert old not in section
            assert old not in flat(REPORT_DESIGN)

    def test_where_to_start_follows_the_rule(self):
        text = report(checked_prs(9) + [pr(10, ci_times=(), ci_unread=(), title="No checks")])
        items = where_to_start_items(text)
        assert items[0].startswith("1. **Comprehension.**")
        assert items[1].startswith("2. **Checks run on every change.**")
        assert items[1].endswith(CI_RAN.question)
        assert items[2].startswith("3. ✨ **What's working.** 9 of the 10 merged pull requests")

    def test_an_unknown_delegation_is_where_to_start_when_nothing_is_below_sharing(self):
        items = where_to_start_items(report(checked_prs(10)))
        assert items[1].startswith("2. **AI Delegation & Governance.**")
        assert items[1].endswith(MIN_AGENT_INVOLVED_PRS.question)

    def test_prs_are_named_with_their_titles(self):
        pulls = checked_prs(9, author="agent-robpurdie")
        pulls += [pr(10, ci_times=(), ci_unread=(), title="No checks")]
        text = report(pulls)
        assert "The exception is #10 (No checks)." in text
        assert "Take a recent change an agent helped write: pull request #9 (Change 9)." in text
        assert "the most recent change an agent helped write is #9 (Change 9)." in text
        assert "💬 **Questions, using #9 (Change 9):**" in text

    def test_without_agent_work_the_most_recent_pr_anchors_comprehension(self):
        text = report(checked_prs(10))
        assert (
            "No change in the 90 days shows declared AI involvement, so take the most recent "
            "one: pull request #10 (Change 10)." in text
        )

    def test_comprehension_disproof_quotes_methodology_with_the_anchor(self):
        text = report(checked_prs(10, author="agent-robpurdie"))
        section = part(text, "## 🧠 Comprehension")
        line = next(x for x in section.splitlines() if x.startswith("**What would prove it"))
        quoted = line.removeprefix("**What would prove it wrong:** ")
        assert "approved #10 (Change 10)," in quoted
        assert (
            flat(quoted.replace("#10 (Change 10)", "the change")).lower()
            in flat(METHODOLOGY).lower()
        )

    def test_comprehension_has_the_layer_table_and_level_conditions(self):
        section = part(report(prs(10)), "## 🧠 Comprehension")
        assert "| Intent | Why was the change made? | |" in section
        assert (
            "- Exploring: whoever directed or approved the change doesn't understand its intent "
            "or its behavior." in section
        )

    def test_starting_values_as_percentages(self):
        text = report(checked_prs(9) + [pr(10, ci_times=(), ci_unread=())])
        assert "**This team:** 9 of 10. Practicing needs 80%, Sharing needs 95%." in text
        assert "**This team:** 9 of 10. Practicing needs 50%, Sharing needs 75%." in text

    def test_teams_are_alphabetical(self):
        teams = {
            "@org/c": prs(10),
            "@org/b": prs(10, start=20),
            "@org/a": prs(10, start=40),
        }
        text = render(assess_teams(teams, LISTS))
        assert [cells(row)[0] for row in glance_rows(text)] == ["@org/a", "@org/b", "@org/c"]
        headings = [line for line in text.splitlines() if line.startswith("## @")]
        assert headings == ["## @org/a", "## @org/b", "## @org/c"]

    def test_without_codeowners_the_team_is_the_whole_repository(self):
        assert cells(glance_rows(report(prs(10)))[0])[0] == "Whole repository"

    def test_one_team_has_no_team_heading(self):
        text = report(prs(10))
        assert "## Whole repository" not in text
        assert "\n### " in text  # signal findings sit one level below the sections

    def test_several_teams_nest_their_sections(self):
        text = mixed_report()
        assert "## @org/a\n\n### 💬 Where to start the conversation" in text
        assert "\n#### " in text
        assert "## 💬 Where to start" not in text.replace("### 💬", "")

    def test_a_team_without_enough_data(self):
        text = report(prs(3))
        items = where_to_start_items(text)
        assert len(items) == 2
        assert items[1].startswith("2. **Not enough data.**")
        assert items[1].endswith(MIN_MERGED_PRS.question)
        assert "### Not enough data" in part(text, "## 🔍 Questions to explore")
        assert "## ✨ What's working" not in text

    def test_dimensions_show_not_enough_data(self):
        assert cells(glance_rows(report(prs(3)))[0])[1:3] == ["Not enough data"] * 2

    def test_counts_people_and_agents_in_at_a_glance(self):
        pulls = prs(9, author="agent-robpurdie", reviews=(review("alice"),))
        pulls += [pr(10, "alice", reviews=())]
        assert (
            "10 merged pull requests, 9 of them with declared AI involvement. One person "
            "(`alice`) wrote or reviewed all of them, working with one agent account "
            "(`agent-robpurdie`)." in report(pulls)
        )


class TestSignal4InTheReport:
    def text(self, pulls):
        """The report for these PRs, plus enough others for the team to be read."""
        config = AgentConfigSource(status="found", paths=("AGENTS.md",))
        pulls = pulls + prs(10, start=100, files=WITH_TESTS, reviews=())
        result = assess(
            "example-org/example-repo", WINDOW, pulls, NO_CODEOWNERS, LISTS, agent_config=config
        )
        return render(result)

    def test_counts_changes_made_only_to_agent_configuration(self):
        pulls = [
            pr(1, files=("AGENTS.md",), reviews=(review("bob"),)),
            pr(2, files=("AGENTS.md", "src/a.py"), reviews=()),
        ]
        text = self.text(pulls)
        assert "1 changed only those files; 1 changed them alongside other work." in text
        assert "**This team:** changed, by 2 people." in text

    def test_all_alongside_other_work(self):
        pulls = [
            pr(1, files=("AGENTS.md", "src/a.py"), reviews=()),
            pr(2, files=("AGENTS.md", "src/b.py"), reviews=()),
        ]
        text = self.text(pulls)
        assert (
            "changed in 2 pull requests. All 2 changed them alongside other work, never on their "
            "own." in text
        )
        assert "0 changed only those files" not in text

    def test_all_only_those_files(self):
        pulls = [
            pr(1, files=("AGENTS.md",), reviews=()),
            pr(2, files=("AGENTS.md",), reviews=()),
        ]
        text = self.text(pulls)
        assert "changed in 2 pull requests. All 2 changed only those files." in text
        assert "0 changed them alongside other work" not in text

    def test_kept_by_one_person_uses_its_own_reading(self):
        text = self.text([pr(1, files=("AGENTS.md",), reviews=())])
        block = part(text, "### Agent instructions kept up to date (signal 4)")
        assert "Kept by one person, they reflect one person's view" in block
        assert AGENT_CONFIG_ONE_PERSON.would_prove_wrong[1:] in block
        assert "always written or approved by the same person." in where_to_start_items(text)[1]


class TestNothingDroppedFromTheDetails:
    def test_areas_with_the_same_people_share_a_line(self):
        pulls = [
            pr(1, files=("src/a.py",), reviews=()),
            pr(2, files=("docs/a.md",), reviews=()),
            pr(3, files=("README.md",), reviews=()),
            pr(4, files=("lib/a.py",), reviews=(review("bob"),)),
        ]
        text = report(pulls)
        assert "- `docs/`, `src/` and files at the root: `alice` in each" in text
        assert "- `lib/`: `alice`, `bob`" in text

    def test_ownership_bots_and_machine_accounts_stay(self):
        source = codeowners("*.py alice\n")
        text = report(prs(10) + [pr(30, "dependabot[bot]")], source)
        details = text.split("## How this scan works")[1]
        assert "**CODEOWNERS lines GitHub ignores.**" in details
        assert "came from bots that aren't agents" in details
        assert "`release-robot`" in details


class TestWholeRepositoryFallback:
    """Decision 38: nothing names teams yet, so the report covers the repository as a whole, and
    says it may include several teams' work.
    """

    NOTE = (
        "The whole repository may include several teams' work, so its levels may not describe any "
        "one of them."
    )
    SOURCES = {
        "several owners": codeowners("* @org/platform\n/payments/ @org/payments\n"),
        "no CODEOWNERS": NO_CODEOWNERS,
        "unreadable": CodeownersSource(status="unreadable", error="403 Forbidden"),
    }

    @staticmethod
    def teams_found(text):
        return text.split("<summary>How teams were found</summary>")[1].split("</details>")[0]

    @pytest.mark.parametrize("source", SOURCES)
    def test_one_team_and_a_note_under_the_table(self, source):
        pulls = prs(10) + prs(10, start=20, files=("payments/x.py",))
        text = report(pulls, self.SOURCES[source])
        rows = glance_rows(text)
        assert [cells(row)[0] for row in rows] == ["Whole repository"]
        assert f"{rows[0]}\n\n{self.NOTE}\n" in text

    def test_no_note_when_there_are_several_teams(self):
        assert self.NOTE not in mixed_report()

    @pytest.mark.parametrize("source", SOURCES)
    def test_how_teams_were_found_gives_the_order_of_sources(self, source):
        details = self.teams_found(report(prs(10), self.SOURCES[source]))
        assert (
            "Aints takes teams from a roster the organization provides, then from GitHub team "
            "membership, and otherwise reads the whole repository as one team.\n" in details
        )
        assert "CODEOWNERS shows who looks after which code, not who is on a team." in details
        assert "Teams come from the repository's CODEOWNERS file" not in details

    def test_how_teams_were_found_names_the_codeowners_file(self):
        details = self.teams_found(report(prs(10), self.SOURCES["several owners"]))
        assert "This repository's is `.github/CODEOWNERS`." in details

    def test_how_teams_were_found_says_no_owners_are_named(self):
        details = self.teams_found(report(prs(10)))
        assert "This repository has no CODEOWNERS file, so no owners are named." in details


class TestTeamSource:
    """Decision 38: every report says in its opening lines where its teams came from (#90)."""

    REASON = "no team roster was provided and GitHub team membership wasn't read"
    LINES = {
        TeamSource.ROSTER: "**Where the teams came from:** a roster the organization provided.",
        TeamSource.GITHUB_TEAMS: "**Where the teams came from:** GitHub team membership.",
        TeamSource.WHOLE_REPOSITORY: (
            f"**Where the teams came from:** {REASON}, so the whole repository is reported as "
            "one team."
        ),
    }
    NOTE = TestWholeRepositoryFallback.NOTE

    @staticmethod
    def opening(text):
        return text.split("\n## ")[0]

    def from_source(self, team_source, names=("Payments", "Search")):
        teams = {name: prs(10, start=1 + 20 * i) for i, name in enumerate(names)}
        return render(assess_teams(teams, LISTS, team_source=team_source))

    def check_opening(self, text, team_source):
        paragraphs = self.opening(text).split("\n\n")
        at = paragraphs.index(self.LINES[team_source])
        assert paragraphs[at - 1].startswith("**What Aints looked at:**")
        assert text.count("**Where the teams came from:**") == 1

    def test_every_source_has_a_line(self):
        assert set(self.LINES) == set(TeamSource)

    def test_a_roster(self):
        self.check_opening(self.from_source(TeamSource.ROSTER), TeamSource.ROSTER)

    def test_github_teams(self):
        self.check_opening(self.from_source(TeamSource.GITHUB_TEAMS), TeamSource.GITHUB_TEAMS)

    def test_the_whole_repository(self):
        self.check_opening(report(prs(10)), TeamSource.WHOLE_REPOSITORY)

    def test_the_whole_repository_with_no_pull_requests(self):
        self.check_opening(report([]), TeamSource.WHOLE_REPOSITORY)

    def test_the_opening_line_and_the_note_dont_repeat_each_other(self):
        text = report(prs(10))
        glance = part(text, "## At a glance")
        assert self.REASON in self.opening(text)
        assert self.NOTE in glance
        # Each is said once in the whole report, the details included.
        assert text.count("no team roster was provided") == 1
        assert text.count("GitHub team membership wasn't read") == 1
        assert text.count("reported as one team") == 1
        assert text.count("several teams' work") == 1

    @pytest.mark.parametrize("team_source", [TeamSource.ROSTER, TeamSource.GITHUB_TEAMS])
    @pytest.mark.parametrize("names", [("Payments",), ("Whole repository",), ("A", "B")])
    def test_no_note_when_a_source_names_the_teams(self, team_source, names):
        assert "several teams' work" not in self.from_source(team_source, names)

    def test_report_design_says_the_same(self):
        design = flat(REPORT_DESIGN)
        for sentence in (self.LINES[TeamSource.WHOLE_REPOSITORY], self.NOTE):
            assert design.count(sentence) == 1
        assert design.count("no team roster was provided") == 1

    def test_not_yet_built_names_the_unbuilt_source(self):
        listed = "Also not yet built:\n- Issues assigned to agents\n- GitHub team membership\n"
        assert listed in report(prs(10))
        assert listed in REPORT_DESIGN
        assert "A team roster in the configuration" not in report(prs(10))
        assert "A team roster in the configuration" not in REPORT_DESIGN


class TestLessCommonCases:
    def config_text(self, config):
        pulls = prs(10, files=WITH_TESTS, reviews=())
        return render(
            assess(
                "example-org/example-repo", WINDOW, pulls, NO_CODEOWNERS, LISTS, agent_config=config
            )
        )

    def test_agent_configuration_not_changed(self):
        text = self.config_text(AgentConfigSource(status="found", paths=("AGENTS.md",)))
        block = part(text, "### Agent instructions kept up to date (signal 4)")
        assert "(`AGENTS.md`) are in the repository, but no pull request changed them" in block
        assert "**This team:** not changed in the 90 days." in block

    def test_agent_configuration_not_found_is_unknown_and_may_be_kept_outside(self):
        text = self.config_text(AgentConfigSource(status="missing"))
        block = part(text, "### Agent instructions kept up to date (signal 4)")
        assert "That's unknown, not Exploring" in block
        assert AGENT_CONFIG_OUTSIDE.question in block

    @staticmethod
    def at_sharing(signal):
        """A built counting signal, read as meeting its Sharing value."""
        if signal.status is SignalStatus.NOT_BUILT or signal.key == "8":
            return signal
        return replace(signal, status=SignalStatus.ASSESSED, level=Level.SHARING, met=1, total=1)

    def test_nothing_to_explore(self):
        result = assess("example-org/example-repo", WINDOW, prs(10), NO_CODEOWNERS, LISTS)
        group = result.groups[0]
        group.delegation_unknown = False
        group.signals = [self.at_sharing(s) for s in group.signals]
        explore = part(render(result), "## 🔍 Questions to explore")
        assert (
            "Nothing here: every signal this version checks meets the bar for Sharing." in explore
        )

    def test_a_window_across_two_years(self):
        end = datetime(2027, 2, 28, tzinfo=timezone.utc)
        window = ObservationWindow(start_date=end - timedelta(days=89), end_date=end)
        text = render(assess("example-org/example-repo", window, [], NO_CODEOWNERS, LISTS))
        assert "(December 1, 2026 to February 28, 2027)" in text

    def test_several_agent_accounts(self):
        pulls = prs(5, author="agent-robpurdie") + prs(5, start=10, author="copilot-swe-agent[bot]")
        assert "working with 2 agent accounts (`agent-robpurdie`, `copilot-swe-agent[bot]`)" in (
            report(pulls)
        )

    def test_codeowners_that_couldnt_be_read(self):
        source = CodeownersSource(status="unreadable", error="403 Forbidden")
        details = report(prs(10), source).split("<summary>How teams were found</summary>")[1]
        assert "It couldn't be read (403 Forbidden), so who owns which code is unknown" in details

    def test_no_codeowners_asks_who_looks_after_the_windows_code(self):
        details = report(prs(10)).split("<summary>How teams were found</summary>")[1]
        details = details.split("</details>")[0]
        assert "💬 Who looks after the code changed in the 90 days?" in details
        assert "Some of the code" not in details
        assert "this quarter" not in details


class TestPrTitles:
    @pytest.mark.parametrize(
        "title, shown",
        [
            ("feat: Add X (#51)", "Add X"),
            ("feat(report): Add X", "Add X"),
            ("feat!: Add X", "Add X"),
            ("fix(api)!: Add X", "Add X"),
            ("docs: Add X #51", "Add X"),
            ("CHORE: Add X", "Add X"),
            ("Add X", "Add X"),
            ("Signal 4: Add X", "Signal 4: Add X"),
            ("feature: Add X", "feature: Add X"),
            ("Fix with Copilot", "Fix with Copilot"),
            ("chore:", ""),
            ("fix: (#12)", ""),
            ("", ""),
        ],
    )
    def test_conventional_prefix_and_trailing_reference_are_dropped(self, title, shown):
        assert display_title(title) == shown

    def test_the_report_names_prs_by_their_cleaned_titles(self):
        pulls = checked_prs(9) + [
            pr(10, ci_times=(), ci_unread=(), title="feat(report)!: Add X (#9)")
        ]
        assert "The exception is #10 (Add X)." in report(pulls)

    def test_a_title_that_is_only_a_prefix_shows_the_number_alone(self):
        pulls = checked_prs(9) + [pr(10, ci_times=(), ci_unread=(), title="fix: (#9)")]
        assert "The exception is #10." in report(pulls)


def flat(text):
    return re.sub(r"\s+", " ", text).strip()


REPORT_DESIGN = (Path(__file__).parent.parent / "REPORT_DESIGN.md").read_text(encoding="utf-8")
README = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")


class TestAProfileWithNoOverallLevel:
    """Decision 36: each team gets a level on each dimension, with no overall level. The report,
    its sample in REPORT_DESIGN.md and the README's notes on the preview agree.
    """

    # "no overall level" is how the report says there isn't one.
    OVERALL = re.compile(r"(?<!\bno )\boverall level\b|\| Overall \|", re.IGNORECASE)

    def test_no_report_shows_an_overall_level(self):
        for text in (mixed_report(), report(prs(10, files=WITH_TESTS)), report(prs(3))):
            assert not self.OVERALL.search(text)

    def test_report_design_shows_no_overall_level(self):
        assert not self.OVERALL.search(REPORT_DESIGN)

    def test_report_design_table_has_the_reports_columns(self):
        assert table_rows(REPORT_DESIGN)[0] == table_rows(report(prs(10)))[0]

    def test_report_design_says_what_the_report_says_about_levels(self):
        text = flat(report(prs(10, files=WITH_TESTS)))
        for sentence in (
            "Each team gets a level on each dimension; there's no overall level.",
            "🚧 Every signal checked on this dimension meets Sharing. Shown as Practicing only "
            "because some of its signals aren't checked yet (see *Not yet checked*).",
            "Each team gets a level on each of three dimensions: AI Delegation & Governance, "
            "Engineering Practices and Comprehension. There's no overall level.",
        ):
            assert sentence in flat(REPORT_DESIGN)
            assert sentence in text

    def test_readme_preview_notes_show_no_overall_level(self):
        preview = README.split("## Running the v4 preview")[1].split("\n## ")[0]
        status = next(line for line in README.splitlines() if line.startswith("> **Status:**"))
        for text in (preview, status):
            assert not self.OVERALL.search(text)
            assert "provisional level from" not in text
        assert "each team's profile at a glance" in flat(preview)

    def test_engineering_with_no_readable_signal_has_no_level_on_that_dimension(self):
        result = assess("example-org/example-repo", WINDOW, prs(10), NO_CODEOWNERS, LISTS)
        result.groups[0].level = TeamLevel(
            delegation=Level.PRACTICING,
            engineering=None,
            assessed=("1",),
            unknown=("5a", "6"),
            not_built=(),
            no_level_reason="Engineering Practices unknown: none of its signals could be read",
        )
        text = render(result)
        assert cells(glance_rows(text)[0])[1:3] == ["Practicing (provisional)", "No level"]
        assert "No level on Engineering Practices: none of its signals could be read." in text


CANT_SEE_HEADING = "## 🌫️ What this scan can't see"
UNKNOWN_HERE = "Unknown here, which isn't the same as absent."


def bullets(section):
    """A section's top-level bullets, each with its wrapped lines folded into one."""
    return [flat(item) for item in re.split(r"\n- ", "\n" + section.strip())[1:]]


class TestWhatThisScanCantSee:
    def test_first_item_says_figures_count_only_declared_agent_work(self):
        section = part(report(checked_prs(10, reviews=())), CANT_SEE_HEADING)
        assert bullets(section.split(UNKNOWN_HERE)[1])[0] == (
            "Agent work under a person's own account, when nothing in the commit says an agent "
            "helped. Figures about agent work count only the work that's declared."
        )

    def test_report_design_and_the_report_agree(self):
        designed = part(REPORT_DESIGN, CANT_SEE_HEADING).split(UNKNOWN_HERE)[1]
        section = part(report(checked_prs(10, reviews=())), CANT_SEE_HEADING)
        reported = section.split(UNKNOWN_HERE)[1]
        assert bullets(reported) == bullets(designed)


EST = timezone(timedelta(hours=-5), "EST")
RAN_AT = datetime(2026, 12, 14, 16, 31, tzinfo=EST)


def run_line(text):
    """The line under the report's title, or None when there's no such line."""
    lines = text.splitlines()
    assert lines[0].startswith("# Aints report: ")
    return lines[2] if lines[2].startswith("Run on ") else None


def scanned(**kwargs):
    result = assess("example-org/example-repo", WINDOW, checked_prs(10), NO_CODEOWNERS, LISTS)
    return render(result, **kwargs)


class TestRunLine:
    def test_says_when_and_which_commit(self):
        assert run_line(scanned(ran_at=RAN_AT, commit="494a8a2")) == (
            "Run on December 14, 2026 at 4:31 PM EST, by Aints v4 preview at commit 494a8a2."
        )

    def test_without_a_commit_the_version_part_is_left_out(self):
        text = scanned(ran_at=RAN_AT, commit=None)
        assert run_line(text) == "Run on December 14, 2026 at 4:31 PM EST."
        assert "by Aints" not in text

    def test_says_when_the_code_that_ran_had_local_changes(self):
        assert run_line(scanned(ran_at=RAN_AT, commit="494a8a2", local_changes=True)) == (
            "Run on December 14, 2026 at 4:31 PM EST, by Aints v4 preview at commit 494a8a2, "
            "with local changes."
        )

    @pytest.mark.parametrize(
        "hour, minute, shown",
        [(9, 5, "9:05 AM"), (12, 0, "12:00 PM"), (0, 0, "12:00 AM"), (23, 59, "11:59 PM")],
    )
    def test_twelve_hour_clock(self, hour, minute, shown):
        ran_at = datetime(2026, 3, 2, hour, minute, tzinfo=EST)
        assert run_line(scanned(ran_at=ran_at)) == f"Run on March 2, 2026 at {shown} EST."

    def test_no_time_no_line(self):
        assert run_line(scanned()) is None

    def test_sits_between_the_title_and_about_this_report(self):
        lines = scanned(ran_at=RAN_AT, commit="494a8a2").splitlines()
        assert lines[1] == "" and lines[3] == ""
        assert lines[4].startswith("**About this report.**")

    def test_report_design_shows_the_same_line(self):
        designed = REPORT_DESIGN.splitlines()[2]
        assert designed == run_line(scanned(ran_at=RAN_AT, commit="494a8a2"))


class TestLargeNumbers:
    def test_counts_of_a_thousand_or_more_have_commas(self):
        pulls = checked_prs(1199) + [pr(1200, ci_times=(), ci_unread=(), title="Change 1200")]
        text = report(pulls)
        assert "1,200 merged pull requests" in text
        assert "automated checks ran before merging on 1,199 of 1,200 merged pull requests" in text
        assert "1200 merged" not in text

    def test_pull_request_numbers_keep_no_commas(self):
        text = report(checked_prs(1199) + [pr(1200, ci_times=(), ci_unread=(), title="Change")])
        assert "The exception is #1200 (Change)." in text


METHODOLOGY = (Path(__file__).parent.parent / "METHODOLOGY.md").read_text(encoding="utf-8")
