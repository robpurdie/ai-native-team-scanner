"""v4: decision 34. Only people's understanding counts toward Comprehension, and its level comes
from the layers as decision 34 describes. The report and every doc use the same words.
"""

import re
from pathlib import Path

import pytest

from scanner.v4.assessment import assess
from scanner.v4.reporter import render
from scanner.v4.thresholds import (
    COMPREHENSION,
    COMPREHENSION_ANSWER_COLUMN,
    COMPREHENSION_LEVELS,
    COMPREHENSION_OPENING,
)
from tests.v4_helpers import MERGED_AT, NO_CODEOWNERS, NO_LISTS, WINDOW, pr

ROOT = Path(__file__).parent.parent


def doc(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def decision(number: int) -> str:
    text = doc("DECISIONS.md")
    start = text.index(f"\n### {number}. ")
    end = text.find("\n### ", start + 1)
    return text[start:end]


LEVELS = {
    "Exploring": (
        "Whoever directed or approved the change doesn't understand its intent or its behavior"
    ),
    "Practicing": (
        "Whoever directed or approved the change understands its intent and behavior. "
        "Implementation may be understood by one person or by none"
    ),
    "Sharing": "More than one person on the team understands every layer, implementation included",
}


class TestTheDecision:
    def test_34_comes_directly_after_32(self):
        text = doc("DECISIONS.md")
        after_32 = text.index("\n### ", text.index("\n### 32. ") + 1)
        assert text[after_32:].startswith("\n### 34. How the layers set Comprehension's level")

    def test_32_notes_the_refinement_at_its_top(self):
        lines = [line for line in decision(32).splitlines() if line.strip()]
        assert lines[0].startswith("### 32. ")
        assert lines[1] == (
            "*Refined by decision 34: only people's understanding counts toward Comprehension, "
            "and the layers set its level as decision 34 describes.*"
        )

    def test_34_refines_32(self):
        assert "*Refines decision 32.*" in decision(34)

    @pytest.mark.parametrize("level", list(LEVELS))
    def test_34_sets_each_level(self, level):
        assert f"**{level}:** {lower_first(LEVELS[level])}." in flat(decision(34))

    def test_34_says_what_would_prove_it_wrong_and_what_was_rejected(self):
        text = flat(decision(34))
        assert (
            "If they're reworked much more often, implementation belongs at Practicing too." in text
        )
        assert "**Rejected:** Counting an AI's understanding toward any layer" in text


class TestTheWording:
    def test_levels_are_decision_34s(self):
        assert COMPREHENSION_LEVELS == LEVELS

    def test_hypothesis(self):
        assert COMPREHENSION.hypothesis == (
            "A repository can't show understanding, only the conditions for it. Where agents "
            "write the code, whoever accepted a change may not understand why it was made or "
            "what it does, and nobody may understand how the code does it."
        )

    def test_what_would_prove_it_wrong(self):
        assert COMPREHENSION.would_prove_wrong == (
            "More than one person on the team, including whoever directed or approved the "
            "change, understands why it was made, what it does and when it fails, and how the "
            "code does it."
        )

    def test_question(self):
        assert COMPREHENSION.question == (
            "For each layer, does whoever directed or approved the change understand it, and how "
            "many people on the team do?"
        )

    def test_answer_column(self):
        assert COMPREHENSION_ANSWER_COLUMN == (
            "Does whoever directed or approved it understand it? How many people on the team do?"
        )

    def test_where_to_start_question(self):
        assert COMPREHENSION_OPENING == (
            "Does whoever directed or approved it understand why the change was made, what it "
            "does and when it fails, and how the code does it? How many people on the team "
            "understand each of those?"
        )

    @pytest.mark.parametrize(
        "text",
        [COMPREHENSION.hypothesis, COMPREHENSION.would_prove_wrong, COMPREHENSION.question],
    )
    def test_methodology_quotes_the_same_words(self, text):
        assert text in flat(doc("METHODOLOGY.md"))


# What decision 34 replaced: an AI's understanding counting toward a layer, and anyone the team
# can point to counting as understanding.
REPLACED = (
    "only by an AI",
    "whose work is checked independently",
    "whose work someone checks",
    "anyone the team can point to",
    "who holds each layer",
)
DOCS = (
    "METHODOLOGY.md",
    "MATURITY_MODEL.md",
    "REPORT_DESIGN.md",
    "README.md",
    "SELF_ASSESSMENT.md",
    "AGENTS.md",
    "SIGNALS.md",
    "VISION.md",
)


class TestNothingOldIsLeft:
    @pytest.mark.parametrize("name", DOCS)
    def test_no_doc_counts_an_ais_understanding(self, name):
        text = flat(doc(name))
        for words in REPLACED:
            assert words not in text, (name, words)

    def test_no_wording_in_the_code_does(self):
        texts = [COMPREHENSION.hypothesis, COMPREHENSION.would_prove_wrong, COMPREHENSION.question]
        texts += [
            COMPREHENSION_OPENING,
            COMPREHENSION_ANSWER_COLUMN,
            *COMPREHENSION_LEVELS.values(),
        ]
        for text in texts:
            for words in REPLACED:
                assert words not in text


# ---------------------------------------------------------------------------- the report

WITH_TESTS = ("src/app.py", "tests/test_app.py")


def comprehension_section(title: str = "Add the parser") -> str:
    pulls = [
        pr(n, files=WITH_TESTS, ci_times=(MERGED_AT,), ci_unread=(), title=f"Change {n}")
        for n in range(1, 10)
    ]
    pulls.append(pr(10, files=WITH_TESTS, ci_times=(MERGED_AT,), ci_unread=(), title=title))
    text = render(assess("example-org/example-repo", WINDOW, pulls, NO_CODEOWNERS, NO_LISTS))
    return text.split("## 🧠 Comprehension")[1].split("\n## ")[0]


class TestTheReport:
    def test_questions_name_the_anchor_with_its_title(self):
        assert "💬 **Questions, using #10 (Add the parser):**" in comprehension_section()

    def test_what_would_prove_it_wrong_names_the_anchor_with_its_title(self):
        assert (
            "**What would prove it wrong:** more than one person on the team, including whoever "
            "directed or approved #10 (Add the parser), understands why it was made, what it "
            "does and when it fails, and how the code does it."
        ) in comprehension_section()

    def test_the_table_asks_about_whoever_directed_or_approved_it(self):
        assert f"| Layer | Ask | {COMPREHENSION_ANSWER_COLUMN} |" in comprehension_section()

    def test_what_each_level_needs_is_decision_34s(self):
        section = comprehension_section()
        for level, text in LEVELS.items():
            assert f"- {level}: {lower_first(text)}." in section
