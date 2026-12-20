"""v4: the report shows the coach's answers to unknowns (#101). When the scan couldn't assess
something, the record asks meets_sharing, yes or no. The report shows the answer beside the finding
it belongs to, as what the team said. It never changes a level.
"""

import pytest

from scanner.v4.assessment import assess
from scanner.v4.record import build_records
from scanner.v4.record_read import read_records
from scanner.v4.reporter import render
from tests.v4_helpers import NO_CODEOWNERS, NO_LISTS, WINDOW, prs
from tests.v4_old_records import blank_old_record, filled_old_record
from tests.v4_record_scenario import (
    RAN_AT,
    REPOSITORY,
    blank_record,
    fill,
    save,
    set_field,
    this_repo,
)

RECORDED = "**Recorded in conversation (December 15, 2026):**"
MEETS = "the team says it meets the bar for Sharing here."
DOESNT_MEET = "the team says it doesn't meet the bar for Sharing here."
NOW_PRACTICING = "Recorded when the scan couldn't assess this; it now reads it as Practicing."

# The findings the scan couldn't assess in unknowns(), by the record's id and the report's title.
DELEGATION = ("delegation-unknown", "AI Delegation & Governance")
SIGNAL_4 = ("signal-4", "Agent instructions kept up to date (signal 4)")
SIGNAL_5A = ("signal-5a", "Checks run on every change (signal 5a)")
SIGNAL_6_TITLE = "Changes arrive with tests (signal 6)"


def unknowns():
    """Ten PRs with no declared AI involvement, whose checks and agent instructions weren't read:
    AI Delegation & Governance and signals 4 and 5a are unknown, and signal 6 is assessed.
    """
    return assess(REPOSITORY, WINDOW, prs(10), NO_CODEOWNERS, NO_LISTS)


def unknowns_record() -> str:
    return build_records(unknowns(), RAN_AT)[0][1]


def answered(text: str, where: str, answer: str) -> str:
    return set_field(text, where, "meets_sharing", f'"{answer}"')


def once_unknown(text: str, answer: str) -> str:
    """A record whose signal 6 couldn't be assessed when it was written, with the coach's answer."""
    return set_field(text, "signal-6", "status", f'"unknown"\nmeets_sharing = "{answer}"')


def report(folder, text, result=None) -> str:
    result = result or unknowns()
    save(folder, "r.toml", text)
    return render(result, recorded=read_records(folder, result))


def finding(text: str, title: str) -> str:
    """One finding's part of the report, from its heading to the next."""
    return text.split(f"\n### {title}\n")[1].split("\n## ")[0].split("\n### ")[0]


def section(text: str, heading: str) -> str:
    return text.split(heading)[1].split("\n## ")[0]


class TestBesideItsFinding:
    @pytest.mark.parametrize("answer, shown", [("yes", MEETS), ("no", DOESNT_MEET)])
    @pytest.mark.parametrize("where, title", [DELEGATION, SIGNAL_4, SIGNAL_5A])
    def test_an_answer_shows_after_its_findings_question_and_nowhere_else(
        self, tmp_path, where, title, answer, shown
    ):
        text = report(tmp_path, answered(unknowns_record(), where, answer))
        lines = [line for line in finding(text, title).split("\n") if line]
        assert lines[-2].startswith("💬 **Question:**")
        assert lines[-1] == f"{RECORDED} {shown}"
        assert text.count("Recorded in conversation") == 1

    def test_a_yes_and_a_no_each_show_beside_their_own_finding(self, tmp_path):
        record = answered(unknowns_record(), "signal-4", "no")
        text = report(tmp_path, answered(record, "signal-5a", "yes"))
        assert f"{RECORDED} {DOESNT_MEET}\n" in finding(text, SIGNAL_4[1])
        assert f"{RECORDED} {MEETS}\n" in finding(text, SIGNAL_5A[1])
        assert text.count("Recorded in conversation") == 2

    def test_case_and_spaces_are_ignored(self, tmp_path):
        text = report(tmp_path, answered(unknowns_record(), "signal-5a", " Yes "))
        assert f"{RECORDED} {MEETS}\n" in finding(text, SIGNAL_5A[1])


class TestWithTheOtherAnswers:
    def test_with_an_explanation_and_no_outcome(self, tmp_path):
        record = fill(unknowns_record(), "signal-5a", "", "Checks run in *another* system.")
        text = report(tmp_path, answered(record, "signal-5a", "yes"))
        assert f"{RECORDED} {MEETS} Checks run in \\*another\\* system.\n" in finding(
            text, SIGNAL_5A[1]
        )

    def test_after_the_outcome_and_before_the_explanation(self, tmp_path):
        record = fill(unknowns_record(), "signal-5a", "revised", "Checks run overnight.")
        text = report(tmp_path, answered(record, "signal-5a", "no"))
        assert (
            f"{RECORDED} revised. The team says it doesn't meet the bar for Sharing here. "
            "Checks run overnight.\n"
        ) in finding(text, SIGNAL_5A[1])


class TestBlankAnswers:
    def test_a_blank_record_adds_nothing(self, tmp_path):
        assert "Recorded in conversation" not in report(tmp_path, unknowns_record())

    def test_an_explanation_alone_adds_nothing(self, tmp_path):
        record = fill(unknowns_record(), "signal-5a", "", "Only an explanation.")
        text = report(tmp_path, record)
        assert "Recorded in conversation" not in text
        assert "Only an explanation." not in text

    def test_an_outcome_with_a_blank_answer_shows_only_the_outcome(self, tmp_path):
        text = report(tmp_path, fill(unknowns_record(), "signal-5a", "confirmed"))
        assert f"\n{RECORDED} confirmed.\n" in finding(text, SIGNAL_5A[1])
        assert "the bar for Sharing here" not in text


class TestWhenTheScanCanNowAssessIt:
    def test_the_answer_says_so(self, tmp_path):
        text = report(tmp_path, once_unknown(blank_record(), "yes"), this_repo())
        assert f"{RECORDED} {MEETS} {NOW_PRACTICING}\n" in finding(text, SIGNAL_6_TITLE)

    def test_after_everything_else_that_was_recorded(self, tmp_path):
        record = fill(blank_record(), "signal-6", "confirmed", "Tests come first.")
        text = report(tmp_path, once_unknown(record, "yes"), this_repo())
        assert (
            f"{RECORDED} confirmed. The team says it meets the bar for Sharing here. "
            f"Tests come first. {NOW_PRACTICING}\n"
        ) in finding(text, SIGNAL_6_TITLE)

    def test_a_finding_the_scan_no_longer_produces_is_listed_as_not_matched(self, tmp_path):
        record = answered(unknowns_record(), "delegation-unknown", "yes")
        text = report(tmp_path, record, this_repo())
        assert "the finding delegation-unknown for Whole repository" in text
        assert "the bar for Sharing here" not in text


class TestLevelsStay:
    @pytest.mark.parametrize("answer", ["yes", "no"])
    def test_no_answer_changes_a_level_or_where_to_start(self, tmp_path, answer):
        record = unknowns_record()
        for where, _ in (DELEGATION, SIGNAL_4, SIGNAL_5A):
            record = answered(record, where, answer)
        before, after = render(unknowns()), report(tmp_path, record)
        assert after.count("Recorded in conversation") == 3
        for heading in ("## At a glance", "## 💬 Where to start the conversation"):
            assert section(before, heading) == section(after, heading)
        for _, title in (DELEGATION, SIGNAL_4, SIGNAL_5A):
            without_answer = finding(after, title).split(RECORDED)[0]
            assert finding(before, title).strip() == without_answer.strip()


class TestOlderRecords:
    @pytest.mark.parametrize("version", [1, 2])
    @pytest.mark.parametrize("answer, shown", [("yes", MEETS), ("no", DOESNT_MEET)])
    def test_an_answer_shows_from_every_format(self, tmp_path, version, answer, shown):
        record = once_unknown(blank_old_record(version), answer)
        text = report(tmp_path, record, this_repo())
        assert f"{RECORDED} {shown} {NOW_PRACTICING}\n" in finding(text, SIGNAL_6_TITLE)

    @pytest.mark.parametrize("version", [1, 2])
    def test_records_without_an_answer_read_as_before(self, tmp_path, version):
        text = report(tmp_path, filled_old_record(version), this_repo())
        assert text.count("Recorded in conversation") == 6
        assert "the bar for Sharing here" not in text
