"""v4: signals 8 (ownership spread) and 10 (review depth) in the conversation record. When a signal
raises its question, or is unknown (the report still asks its question then), its table carries
the signal's hypothesis, what would prove it wrong and its question, then an outcome and the
team's explanation for the coach, as findings do. A signal that was read and raised no question
has no coach fields. Every table says whether its signal raised its question, so a record written
before these fields existed counts as filled in, and a rerun keeps it.
"""

import tomllib
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from scanner.v4.assessment import assess
from scanner.v4.models import SignalResult, SignalStatus
from scanner.v4.record import build_records, can_overwrite, is_blank
from scanner.v4.thresholds import OWNERSHIP_SPREAD, REVIEW_DEPTH
from tests.v4_helpers import MERGED_AT, NO_CODEOWNERS, NO_LISTS, WINDOW, pr, prs, review

RAN_AT = datetime(2026, 12, 14, 16, 31, tzinfo=timezone(timedelta(hours=-5)))
EXPLANATION_COMMENT = (
    "# the team's explanation, never who said it. Write it to make sense on its own: the report "
    "shows it beside its finding"
)
OUTCOME_LINE = 'outcome = ""      # confirmed, revised or disproved'
TABLES = {"8": "ownership_spread", "10": "review_depth"}
WORDING = {
    "8": (
        OWNERSHIP_SPREAD.hypothesis,
        OWNERSHIP_SPREAD.would_prove_wrong,
        OWNERSHIP_SPREAD.question.format(days=90),
    ),
    "10": (REVIEW_DEPTH.hypothesis, REVIEW_DEPTH.would_prove_wrong, REVIEW_DEPTH.question),
}
NEW_FIELDS = ("hypothesis", "would_prove_wrong", "question", "outcome", "explanation")
BIG = (("src/app.py", 300, 0),)


def quick(number, author="alice", reviewer="carol", file_lines=BIG):
    """A large PR approved a minute after its last change, without comment."""
    return pr(
        number,
        author=author,
        files=("src/app.py",),
        file_lines=file_lines,
        reviews=(review(reviewer),),
        head_committed_at=MERGED_AT - timedelta(minutes=1),
        comments=(),
    )


def docs_only(start=10, author="alice"):
    """Five unreviewed PRs in an area nobody else touched."""
    return prs(5, start=start, author=author, files=("docs/a.md",), reviews=())


def both_raised():
    """Signal 8: 1 of 2 areas with two people. Signal 10: 5 of 5 reviewed PRs quick."""
    return [quick(n) for n in range(1, 6)] + docs_only()


def neither_raised():
    """One area with two people; ten small, quickly approved PRs, so none is a quick approval."""
    return [quick(n, file_lines=(("src/app.py", 5, 0),)) for n in range(1, 11)]


def ten_unknown():
    """Signal 8 raised; signal 10 unknown, because line counts weren't read."""
    return [quick(n, file_lines=None) for n in range(1, 6)] + docs_only()


def eight_unknown():
    """Signal 10 raised; signal 8 unknown. Unread reviews make both unknown in a real scan, so
    signal 8's reading is set by hand to test the record on its own.
    """
    result = assess("o/r", WINDOW, both_raised(), NO_CODEOWNERS, NO_LISTS)
    (group,) = result.groups
    unknown = SignalResult(
        key="8",
        name="Ownership spread",
        dimension="Comprehension",
        status=SignalStatus.UNKNOWN,
        reason="couldn't read reviews on 1 of 10 merged PRs",
    )
    signals = tuple(unknown if s.key == "8" else s for s in group.signals)
    return replace(result, groups=[replace(group, signals=signals)])


def text_of(pulls_or_result):
    result = pulls_or_result
    if isinstance(pulls_or_result, list):
        result = assess("o/r", WINDOW, pulls_or_result, NO_CODEOWNERS, NO_LISTS)
    ((_, text),) = build_records(result, RAN_AT, commit="494a8a2")
    return text


def tables(text):
    comprehension = tomllib.loads(text)["comprehension"]
    return {key: comprehension[name] for key, name in TABLES.items()}


def section(text, key):
    """The lines of one signal's table, from its header to the next table."""
    lines = text.splitlines()
    start = next(
        i for i, line in enumerate(lines) if line.startswith(f"[comprehension.{TABLES[key]}]")
    )
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("[")), len(lines))
    return lines[start:end]


def set_field(text, key, field, value):
    """text with one field in one signal's table set to value."""
    lines = text.splitlines()
    first = text.splitlines().index(section(text, key)[0])
    for i in range(first, len(lines)):
        if lines[i].startswith(f"{field} = "):
            lines[i] = f'{field} = "{value}"'
            return "\n".join(lines) + "\n"
    raise AssertionError(f"{field} not in signal {key}'s table")


def as_written_before(text):
    """The record as the previous version wrote it: signals 8 and 10's tables hold only the
    observed values, with no raises_question and no coach fields or comments.
    """
    out = []
    in_table = False
    for line in text.splitlines():
        if line.startswith("["):
            in_table = line.startswith(tuple(f"[comprehension.{t}]" for t in TABLES.values()))
        if in_table and (
            line.startswith(("raises_question = ", *(f"{f} = " for f in NEW_FIELDS)))
            or line.startswith("#")
        ):
            continue
        out.append(line)
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------- what's written


class TestBothRaised:
    def test_each_table_says_its_question_was_raised(self):
        for table in tables(text_of(both_raised())).values():
            assert table["raises_question"] is True

    def test_observed_values_unchanged(self):
        spread, depth = tables(text_of(both_raised())).values()
        assert (spread["areas_with_two_or_more_people"], spread["areas"]) == (1, 2)
        assert (depth["quick_approvals"], depth["reviewed_prs"]) == (5, 5)
        assert depth["quick"] == [1, 2, 3, 4, 5]

    @pytest.mark.parametrize("key", ["8", "10"])
    def test_the_signals_own_wording(self, key):
        table = tables(text_of(both_raised()))[key]
        assert (table["hypothesis"], table["would_prove_wrong"], table["question"]) == WORDING[key]

    def test_the_window_length_is_filled_in(self):
        question = tables(text_of(both_raised()))["8"]["question"]
        assert "{days}" not in question and "in the 90 days" in question

    @pytest.mark.parametrize("key", ["8", "10"])
    def test_coach_fields_blank(self, key):
        table = tables(text_of(both_raised()))[key]
        assert (table["outcome"], table["explanation"]) == ("", "")

    @pytest.mark.parametrize("key", ["8", "10"])
    def test_laid_out_as_findings_are(self, key):
        lines = section(text_of(both_raised()), key)
        assert lines[1] == "# What the scan observed. Leave as is."
        coach = lines.index("# For the coach:")
        assert (
            lines[coach + 1 :]
            == [OUTCOME_LINE, EXPLANATION_COMMENT, 'explanation = ""', ""][: len(lines) - coach - 1]
        )
        assert lines.index("raises_question = true") < lines.index(
            next(line for line in lines if line.startswith("hypothesis = "))
        )

    @pytest.mark.parametrize("key,number", [("8", "signal 8"), ("10", "signal 10")])
    def test_the_table_line_names_the_signal(self, key, number):
        header = section(text_of(both_raised()), key)[0]
        assert header.endswith(f"# {number}")


class TestNeitherRaised:
    @pytest.mark.parametrize("key", ["8", "10"])
    def test_no_hypothesis_or_coach_fields(self, key):
        table = tables(text_of(neither_raised()))[key]
        assert table["raises_question"] is False
        assert not set(NEW_FIELDS) & set(table)

    @pytest.mark.parametrize("key", ["8", "10"])
    def test_no_coach_comments(self, key):
        lines = section(text_of(neither_raised()), key)
        assert "# For the coach:" not in lines
        assert EXPLANATION_COMMENT not in lines

    def test_exact_tables(self):
        spread, depth = tables(text_of(neither_raised())).values()
        assert spread == {
            "status": "assessed",
            "areas_with_two_or_more_people": 1,
            "areas": 1,
            "raises_question": False,
        }
        assert depth == {
            "status": "assessed",
            "quick_approvals": 0,
            "reviewed_prs": 10,
            "quick": [],
            "raises_question": False,
        }


class TestUnknown:
    """The report still asks an unknown signal's question, so the coach records its outcome."""

    @pytest.mark.parametrize(
        "make,unknown,raised", [(ten_unknown, "10", "8"), (eight_unknown, "8", "10")]
    )
    def test_one_unknown(self, make, unknown, raised):
        found = tables(text_of(make()))
        hypothesis, would_prove_wrong, question = WORDING[unknown]
        assert found[unknown] == {
            "status": "unknown",
            "raises_question": False,
            "hypothesis": hypothesis,
            "would_prove_wrong": would_prove_wrong,
            "question": question,
            "outcome": "",
            "explanation": "",
        }
        assert found[raised]["raises_question"] is True
        assert (found[raised]["outcome"], found[raised]["explanation"]) == ("", "")

    @pytest.mark.parametrize("make,key", [(ten_unknown, "10"), (eight_unknown, "8")])
    def test_coach_comments_present(self, make, key):
        lines = section(text_of(make()), key)
        assert "# For the coach:" in lines
        assert OUTCOME_LINE in lines
        assert lines[lines.index('explanation = ""') - 1] == EXPLANATION_COMMENT

    def test_both_unknown(self):
        for key, table in tables(text_of(prs(10))).items():
            assert table["status"] == "unknown"
            assert table["question"] == WORDING[key][2]
            assert (table["outcome"], table["explanation"]) == ("", "")


# ---------------------------------------------------------------------------- blank or filled in


SCENARIOS = [both_raised, neither_raised, ten_unknown, eight_unknown, lambda: prs(10)]
IDS = ["both-raised", "neither-raised", "10-unknown", "8-unknown", "both-unknown"]


class TestBlank:
    @pytest.mark.parametrize("make", SCENARIOS, ids=IDS)
    def test_fresh_records_are_blank_and_can_be_replaced(self, make):
        text = text_of(make())
        assert is_blank(text)
        assert can_overwrite(text, text)

    @pytest.mark.parametrize(
        "make,key",
        [(both_raised, "8"), (both_raised, "10"), (ten_unknown, "10"), (eight_unknown, "8")],
        ids=["8-raised", "10-raised", "10-unknown", "8-unknown"],
    )
    @pytest.mark.parametrize("field", ["outcome", "explanation"])
    def test_filling_in_a_new_field(self, make, key, field):
        text = text_of(make())
        filled = set_field(text, key, field, "revised" if field == "outcome" else "They pair")
        assert not is_blank(filled)
        assert not can_overwrite(filled, text)

    @pytest.mark.parametrize("key", ["8", "10"])
    def test_a_missing_coach_field_counts_as_filled_in(self, key):
        text = text_of(both_raised())
        lines = text.splitlines()
        first = lines.index(section(text, key)[0])
        gone = lines.index('explanation = ""', first)
        without = "\n".join(lines[:gone] + lines[gone + 1 :]) + "\n"
        # Only that table's explanation line is gone: findings keep theirs.
        assert without.count('explanation = ""') == text.count('explanation = ""') - 1
        assert not is_blank(without)


class TestRaisesQuestionChanged:
    @pytest.mark.parametrize("key", ["8", "10"])
    def test_anything_but_true_or_false_counts_as_filled_in(self, key):
        text = text_of(neither_raised())
        changed = set_field(text, key, "raises_question", "no")
        tomllib.loads(changed)
        assert not is_blank(changed)
        assert not can_overwrite(changed, text)


class TestWrittenBefore:
    """A record from the previous version has no raises_question, so a rerun can't tell whether
    its signals raised questions the coach may have answered. It counts as filled in and is kept.
    """

    @pytest.mark.parametrize("make", SCENARIOS, ids=IDS)
    def test_stops_a_rerun(self, make):
        fresh = text_of(make())
        earlier = as_written_before(fresh)
        tomllib.loads(earlier)
        assert "raises_question" not in earlier
        assert not is_blank(earlier)
        assert not can_overwrite(earlier, fresh)


# ---------------------------------------------------------------------------- every record


class TestEveryRecord:
    LOGINS = ("alice-dev", "bob-dev", "carol-dev")

    def scan(self):
        pulls = [quick(n, author="alice-dev", reviewer="carol-dev") for n in range(1, 6)]
        pulls += docs_only(author="bob-dev")
        return assess("example-org/example-repo", WINDOW, pulls, NO_CODEOWNERS, NO_LISTS)

    @pytest.mark.parametrize("make", SCENARIOS, ids=IDS)
    def test_parses(self, make):
        tomllib.loads(text_of(make()))

    def test_the_test_data_raises_both(self):
        for table in tables(text_of(self.scan())).values():
            assert table["raises_question"] is True

    def test_no_login_outside_repository_and_team(self):
        for _, text in build_records(self.scan(), RAN_AT):
            tomllib.loads(text)
            rest = "\n".join(
                line
                for line in text.splitlines()
                if not line.startswith(("repository = ", "team = "))
            )
            for login in self.LOGINS:
                assert login not in rest, login
