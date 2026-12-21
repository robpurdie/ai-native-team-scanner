"""v4: the report's wording comes from the docs (#45). Every text the report quotes is in
SIGNALS.md or METHODOLOGY.md word for word, so the docs stay the source.
"""

import re
from pathlib import Path

import pytest

from scanner.v4.thresholds import (
    AGENT_CONFIG_MAINTAINED,
    AGENT_CONFIG_ONE_PERSON,
    CHANGES_WITH_TESTS,
    CI_RAN,
    COMPREHENSION,
    COMPREHENSION_ANSWER_COLUMN,
    COMPREHENSION_LAYERS,
    COMPREHENSION_LEVELS,
    COMPREHENSION_OPENING,
    HUMAN_REVIEW,
    HUMAN_REVIEW_UNKNOWN_QUESTION,
    MAX_UNOWNED_FILE_SHARE,
    NO_CODEOWNERS_QUESTION,
    OWNERSHIP_SPREAD,
    PLAIN_NAMES,
    REVIEW_DEPTH,
    SPOTLIGHT_QUESTION,
    VERIFICATION,
)

ROOT = Path(__file__).parent.parent
SIGNALS = (ROOT / "SIGNALS.md").read_text(encoding="utf-8")
METHODOLOGY = (ROOT / "METHODOLOGY.md").read_text(encoding="utf-8")


def flat(text: str) -> str:
    """Text with line breaks and indentation folded to single spaces."""
    return re.sub(r"\s+", " ", text).strip()


def signal_section(key: str) -> str:
    """The part of SIGNALS.md under a signal's heading, up to the next heading."""
    number = re.match(r"S?\d+", key).group(0)
    start = SIGNALS.index(f"\n### {number}. ")
    end = SIGNALS.find("\n### ", start + 1)
    return SIGNALS[start:end] if end != -1 else SIGNALS[start:]


def sub_signal(key: str) -> str:
    """For 5a, 5b or 5c, the sub-signal's letter as SIGNALS.md writes it; "" otherwise."""
    letter = key[-1] if key[-1] in "abc" and key[:-1].isdigit() else ""
    return f"{letter}: " if letter else ""


class TestPlainNames:
    def test_every_signal_has_one(self):
        expected = {"1", "2", "3", "4", "5a", "5b", "5c", "6", "7"}
        expected |= {"8", "9", "10", "11", "12", "13", "S1", "S2", "S3", "S4"}
        assert set(PLAIN_NAMES) == expected

    @pytest.mark.parametrize("key", sorted(PLAIN_NAMES))
    def test_each_is_in_its_signals_section(self, key):
        section = flat(signal_section(key))
        assert "**Plain name" in section
        assert f"{sub_signal(key)}{PLAIN_NAMES[key]}" in section

    def test_the_report_names_from_the_design(self):
        assert PLAIN_NAMES["2"] == "Agent changes pass their checks"
        assert PLAIN_NAMES["4"] == "Agent instructions kept up to date"
        assert PLAIN_NAMES["5a"] == "Checks run on every change"
        assert PLAIN_NAMES["5c"] == "Changes arrive through pull requests"


BUILT = {
    "1": HUMAN_REVIEW,
    "2": VERIFICATION,
    "4": AGENT_CONFIG_MAINTAINED,
    "5a": CI_RAN,
    "6": CHANGES_WITH_TESTS,
}


class TestGoodNews:
    """A counting signal that meets its Sharing value has its own reading, and its own way to be
    wrong: a practice can look healthy without being healthy."""

    @pytest.mark.parametrize("key", sorted(BUILT))
    def test_sharing_reading_is_quoted_from_signals(self, key):
        section = flat(signal_section(key))
        assert "**When it meets Sharing:**" in section
        assert f"{sub_signal(key)}{BUILT[key].sharing_reading}" in section

    @pytest.mark.parametrize("key", sorted(BUILT))
    def test_healthy_disproof_is_quoted_from_signals(self, key):
        section = flat(signal_section(key))
        assert "**What would prove it wrong, when it looks healthy:**" in section
        assert f"{sub_signal(key)}{BUILT[key].healthy_would_prove_wrong}" in section

    @pytest.mark.parametrize("key", ["1", "3", "5", "7"])
    def test_signals_not_built_have_both_parts_too(self, key):
        section = signal_section(key)
        assert "**When it meets Sharing:**" in section
        assert "**What would prove it wrong, when it looks healthy:**" in section

    def test_the_three_disproofs_from_the_design(self):
        assert VERIFICATION.healthy_would_prove_wrong == (
            "Checks that pass without testing what matters."
        )
        assert CI_RAN.healthy_would_prove_wrong == (
            "Checks that run but aren't required, so a change could merge without them."
        )
        assert CHANGES_WITH_TESTS.healthy_would_prove_wrong == (
            "Test changes that don't actually test the change."
        )

    def test_spotlight_question_is_stated_once_in_methodology(self):
        assert SPOTLIGHT_QUESTION == (
            "How does this practice help your team, and what advice would you give a team just "
            "starting out with it?"
        )
        assert flat(METHODOLOGY).count(SPOTLIGHT_QUESTION) == 1
        assert SPOTLIGHT_QUESTION not in flat(SIGNALS)


class TestSignal1Wording:
    def test_hypothesis_disproof_and_question_are_quoted_from_signals(self):
        section = flat(signal_section("1"))
        assert f"**Hypothesis:** {HUMAN_REVIEW.hypothesis[0].lower()}" in section
        assert HUMAN_REVIEW.hypothesis[1:] in section
        assert HUMAN_REVIEW.would_prove_wrong[1:] in section
        assert HUMAN_REVIEW.question in section

    def test_the_unknown_question_is_quoted_from_signals(self):
        assert HUMAN_REVIEW_UNKNOWN_QUESTION in flat(signal_section("1"))


class TestSignal4KeptByOnePerson:
    def test_reading_and_disproof_are_quoted_from_signals(self):
        section = flat(signal_section("4"))
        assert AGENT_CONFIG_ONE_PERSON.hypothesis in section
        assert AGENT_CONFIG_ONE_PERSON.would_prove_wrong in section

    def test_keeps_the_signals_question(self):
        assert AGENT_CONFIG_ONE_PERSON.question == AGENT_CONFIG_MAINTAINED.question


class TestSignal10Wording:
    """Decision 29: no unsupported "often" about teams that pair or mob."""

    PAIRING = (
        "Teams that pair or mob (work on a change together, live) can leave no review comments "
        "at all"
    )

    def test_the_report_says_can_not_often(self):
        assert self.PAIRING in REVIEW_DEPTH.would_prove_wrong
        assert "often" not in REVIEW_DEPTH.would_prove_wrong

    def test_signals_says_the_same(self):
        section = flat(signal_section("10")).replace("**", "")
        assert self.PAIRING in section
        assert "often leave no review comments" not in section


class TestComprehensionWording:
    def test_layers_are_methodologys_table(self):
        assert [layer for layer, _ in COMPREHENSION_LAYERS] == [
            "Intent",
            "Behavior",
            "Implementation",
        ]
        assert COMPREHENSION_LAYERS[0][1] == "Why was the change made?"
        header = f"| Layer | Ask | {COMPREHENSION_ANSWER_COLUMN} |"
        assert header in METHODOLOGY
        for layer, ask in COMPREHENSION_LAYERS:
            assert f"| {layer} | {ask} | |" in METHODOLOGY

    def test_level_conditions_are_methodologys(self):
        assert list(COMPREHENSION_LEVELS) == ["Exploring", "Practicing", "Sharing"]
        for level, condition in COMPREHENSION_LEVELS.items():
            assert f"| {level} | {condition} |" in METHODOLOGY
        assert COMPREHENSION_LEVELS["Exploring"].startswith("Whoever directed or approved")

    def test_opening_question_is_in_methodology(self):
        assert COMPREHENSION_OPENING in flat(METHODOLOGY)

    def test_people_and_agents_understand_rather_than_hold(self):
        texts = [COMPREHENSION.hypothesis, COMPREHENSION.would_prove_wrong, COMPREHENSION.question]
        texts += [COMPREHENSION_OPENING, COMPREHENSION_ANSWER_COLUMN]
        texts += list(COMPREHENSION_LEVELS.values())
        for text in texts:
            assert not re.search(r"\b(hold|holds|held)\b", text), text


class TestOwnershipQuestions:
    @pytest.mark.parametrize("question", [MAX_UNOWNED_FILE_SHARE.question, NO_CODEOWNERS_QUESTION])
    def test_quoted_from_team_grouping_with_n_for_the_window(self, question):
        start = SIGNALS.index("\n### Team grouping")
        section = SIGNALS[start : SIGNALS.index("\n### ", start + 1)]
        assert "{days}" in question
        assert question.format(days="N") in flat(section)

    def test_signal_8_question_quoted_with_n_for_the_window(self):
        assert "{days}" in OWNERSHIP_SPREAD.question
        assert OWNERSHIP_SPREAD.question.format(days="N") in flat(signal_section("8"))


class TestWhereToStart:
    def test_the_rule_is_written_in_methodology(self):
        assert "## Where to start the conversation" in METHODOLOGY
        section = METHODOLOGY.split("## Where to start the conversation")[1].split("\n## ")[0]
        for words in (
            "Comprehension",
            "most recent agent-involved PR",
            "lower signal number",
            "unknown",
            "at most three",
        ):
            assert words.lower() in flat(section).lower(), words
