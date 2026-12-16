"""v4: Comprehension, the third dimension (DECISIONS.md, decision 32; METHODOLOGY.md,
Comprehension). The scan never sets it: it's always to be confirmed in conversation, and its
signals only raise questions.
"""

import inspect
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest

from scanner.v4 import cli
from scanner.v4.assessment import NO_DECLARED_OWNER, assess
from scanner.v4.levels import team_level
from scanner.v4.models import AccountLists
from scanner.v4.reporter import render
from scanner.v4.thresholds import COMPREHENSION
from tests.v4_helpers import (
    MERGED_AT,
    NO_CODEOWNERS,
    WINDOW,
    WINDOW_END,
    codeowners,
    load_recorded,
    mock_repo,
    pr,
    prs,
    review,
)

METHODOLOGY = Path(__file__).parent.parent / "METHODOLOGY.md"
LISTS = AccountLists(
    agent_accounts=frozenset({"agent-robpurdie"}),
    machine_accounts=frozenset(),
)
TO_BE_CONFIRMED = "to be confirmed in conversation"


def run(pulls, source=NO_CODEOWNERS):
    return assess("example-org/example-repo", WINDOW, pulls, source, LISTS)


def merged(days_ago, **kwargs):
    """One PR merged `days_ago` days before the usual merge time."""
    return replace(pr(**kwargs), merged_at=MERGED_AT - timedelta(days=days_ago))


def comprehension(result, name=NO_DECLARED_OWNER):
    return next(f for f in result.findings if f.title == f"Comprehension: {name}")


def flat(text):
    return " ".join(text.split())


FIXTURES = {
    "one team": lambda: run(prs(10, files=("src/a.py", "tests/test_a.py"))),
    "several teams": lambda: run(
        prs(10, files=("a/x.py",)) + prs(10, start=100, files=("b/x.py",)),
        codeowners("/a/ @org/a\n/b/ @org/b\n"),
    ),
    "not enough data": lambda: run(prs(3)),
    "delegation unknown": lambda: run(prs(10, author="alice")),
    "agent work": lambda: run(prs(10, author="agent-robpurdie")),
    "no PRs": lambda: run([]),
}


class TestTheScanCantSetComprehension:
    def test_assess_takes_no_comprehension_level(self):
        assert not any("comprehension" in name for name in inspect.signature(assess).parameters)

    def test_team_level_takes_no_comprehension_level(self):
        params = inspect.signature(team_level).parameters
        assert not any("comprehension" in name for name in params)

    def test_a_comprehension_key_in_the_config_changes_nothing(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")

        def report(*extra):
            client = Mock()
            client.get_repo.return_value = mock_repo(load_recorded())
            code = cli.main(
                ["example-org/example-repo", *extra],
                client_factory=Mock(return_value=client),
                now=WINDOW_END,
            )
            assert code == 0
            return capsys.readouterr().out

        config = tmp_path / "aints.toml"
        config.write_text('comprehension = "sharing"\n')
        assert report("--config", str(config)) == report()

    @pytest.mark.parametrize("fixture", FIXTURES)
    def test_shown_only_as_to_be_confirmed(self, fixture):
        result = FIXTURES[fixture]()
        text = render(result)
        rows = [
            line
            for line in text.split("## At a glance")[1].split("\n## ")[0].splitlines()
            if line.startswith("| ") and not line.startswith("| Team")
        ]
        assert len(rows) == len(result.groups)
        for row in rows:
            assert row.strip(" |").split("|")[-1].strip().lower() == TO_BE_CONFIRMED


class TestTheComprehensionText:
    def test_quotes_methodology_word_for_word(self):
        methodology = flat(METHODOLOGY.read_text(encoding="utf-8"))
        for text in (
            COMPREHENSION.hypothesis,
            COMPREHENSION.would_prove_wrong,
            COMPREHENSION.question,
        ):
            assert flat(text) in methodology

    def test_source_is_methodology(self):
        assert COMPREHENSION.source == "METHODOLOGY.md, Comprehension"

    def test_question_asks_about_each_layer_and_who_understands_it(self):
        question = COMPREHENSION.question
        # Decision 34: the layers are asked about one by one in the report's table; the question
        # asks whether whoever directed or approved the change understands each, and how many
        # people do.
        for words in (
            "For each layer",
            "whoever directed or approved the change",
            "how many people on the team",
        ):
            assert words in question


class TestOneFindingPerTeam:
    @pytest.mark.parametrize("fixture", FIXTURES)
    def test_every_team_gets_exactly_one(self, fixture):
        result = FIXTURES[fixture]()
        titles = [f.title for f in result.findings if f.title.startswith("Comprehension")]
        assert sorted(titles) == sorted(f"Comprehension: {g.name}" for g in result.groups)

    def test_is_in_four_parts_from_the_threshold(self):
        finding = comprehension(run(prs(10)))
        assert finding.hypothesis == COMPREHENSION.hypothesis
        assert finding.would_prove_wrong == COMPREHENSION.would_prove_wrong
        assert finding.question.endswith(COMPREHENSION.question)

    def test_says_it_is_to_be_confirmed_and_counts_neither_way(self):
        observation = comprehension(run(prs(10))).observation
        assert observation.startswith(
            "Comprehension is to be confirmed in conversation: the scan never sets its level, "
            "and it counts neither for nor against the team."
        )

    def test_sits_right_before_the_ownership_spread_finding(self):
        result = run(prs(10, files=("src/a.py",), reviews=()))
        titles = [f.title for f in result.findings]
        at = titles.index(f"Comprehension: {NO_DECLARED_OWNER}")
        assert titles[at + 1] == f"Ownership spread: {NO_DECLARED_OWNER}"

    def test_each_team_keeps_its_own_pair_together(self):
        result = FIXTURES["several teams"]()
        titles = [f.title for f in result.findings]
        for group in result.groups:
            at = titles.index(f"Comprehension: {group.name}")
            assert titles[at + 1].startswith("Ownership spread") and group.name in titles[at + 1]


class TestAnchor:
    def test_most_recent_agent_involved_pr(self):
        pulls = [
            merged(5, number=1, author="agent-robpurdie"),
            merged(2, number=2, author="agent-robpurdie"),
            merged(1, number=3, author="alice"),
        ]
        finding = comprehension(run(pulls))
        assert finding.question.startswith("Take #2. ")
        assert "#2" in finding.observation

    def test_a_tie_goes_to_the_higher_number(self):
        pulls = [
            merged(1, number=7, author="agent-robpurdie"),
            merged(1, number=4, author="agent-robpurdie"),
        ]
        assert comprehension(run(pulls)).question.startswith("Take #7. ")

    def test_without_agent_involvement_falls_back_to_the_most_recent_pr(self):
        pulls = [merged(3, number=1), merged(1, number=2), merged(2, number=3)]
        finding = comprehension(run(pulls))
        assert finding.question.startswith("Take #2. ")
        assert "no declared AI involvement" in finding.observation

    def test_no_prs_means_no_anchor(self):
        finding = comprehension(run([]))
        assert finding.question == COMPREHENSION.question
        assert "No merged PR in the window" in finding.observation


class TestSignal8AsContext:
    def test_below_80_percent_raises_its_question(self):
        pulls = [pr(i, "alice", files=(f"a{i}/x.py",), reviews=()) for i in range(1, 11)]
        observation = comprehension(run(pulls)).observation
        assert "0 of 10 areas changed in the window had two or more people (0%)" in observation
        assert "below the starting value of 80%, so it raises its question" in observation

    def test_at_80_percent_raises_no_question(self):
        pulls = [
            pr(i, "alice", files=(f"a{i}/x.py",), reviews=(review("bob"),) if i <= 8 else ())
            for i in range(1, 11)
        ]
        observation = comprehension(run(pulls)).observation
        assert "8 of 10 areas" in observation
        assert "at or above the starting value of 80%, so it raises no question" in observation

    def test_unknown_says_why(self):
        observation = comprehension(run(prs(10))).observation
        assert "Signal 8, ownership spread: unknown (couldn't read reviews" in observation

    def test_no_areas_says_so(self):
        observation = comprehension(run([])).observation
        assert "Signal 8, ownership spread: no areas changed in the window." in observation


class TestOtherComprehensionSignalsStayNotYetChecked:
    def test_signals_9_12_and_13(self):
        result = run(prs(10))
        for key in ("9", "12", "13"):
            assert any(item.startswith(f"Signal {key}:") for item in result.not_yet_checked)

    def test_signal_10_is_built_so_no_longer_listed(self):
        result = run(prs(10))
        assert not any(item.startswith("Signal 10:") for item in result.not_yet_checked)
