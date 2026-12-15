"""v4: how the report shows a recorded outcome (decision 33). The "Recorded when…" sentence appears
only when what the scan concludes has changed, and says what changed in those terms. In the
Comprehension section, signals 8 and 10 each have their own paragraph, with or without records,
and each recorded outcome sits on its own line under its signal.
"""

import re
from datetime import date

from scanner.v4.assessment import assess
from scanner.v4.models import RecordedOutcome
from scanner.v4.record import build_records
from scanner.v4.record_read import read_records
from scanner.v4.reporter import recorded_line, render
from tests.v4_helpers import NO_CODEOWNERS, NO_LISTS, WINDOW, prs
from tests.v4_record_scenario import (
    RAN_AT,
    REPOSITORY,
    REVIEW_EXPLANATION,
    TESTS_EXPLANATION,
    fill,
    real_record,
    save,
    set_field,
    this_repo,
)

RECORDED = "**Recorded in conversation (December 15, 2026):**"
SIGNAL_8 = "**People per area:**"
SIGNAL_10 = "**Quick approvals:**"
QUICK = (
    "200 lines or more, approved within 10 minutes of the last change, with no comments from "
    "people."
)


def report(tmp_path, text=None, result=None):
    result = result or this_repo()
    folder = tmp_path / "records"
    save(folder, "whole-repository.toml", real_record() if text is None else text)
    return render(result, recorded=read_records(folder, result))


def finding(text: str, title: str) -> str:
    return text.split(f"## {title}")[1].split("\n## ")[0].split("\n### ")[0]


def saw_paragraphs(text: str) -> list:
    """The Comprehension section's paragraphs from What we saw up to What it might mean."""
    section = text.split("## 🧠 Comprehension")[1].split("**What it might mean:**")[0]
    paragraphs = [p for p in section.split("\n\n") if p.strip()]
    start = next(i for i, p in enumerate(paragraphs) if p.startswith("**What we saw:**"))
    return paragraphs[start:]


def outcome(key="6", then=None, now=None, outcome="confirmed") -> RecordedOutcome:
    then = then or {}
    now = now or {}
    return RecordedOutcome(
        key=key,
        outcome=outcome,
        explanation="",
        recorded_on=date(2026, 12, 15),
        then=then,
        now=now,
        changed=then != now,
    )


ASSESSED = {"status": "assessed"}
UNKNOWN = {"status": "unknown"}


# ---------------------------------------------------------------------------- Comprehension


class TestComprehensionLayout:
    def test_this_repository_with_signal_8_confirmed_and_signal_10_revised(self, tmp_path):
        assert saw_paragraphs(report(tmp_path)) == [
            "**What we saw:** the most recent change an agent helped write is #10.",
            f"{SIGNAL_8} Every area of the code changed in the 90 days had one person working on "
            "it: none of the 3 areas had two or more.",
            f"{RECORDED} confirmed.",
            f"{SIGNAL_10} Of the 10 pull requests a person approved, 4 were quick approvals: "
            f"{QUICK}",
            f"{RECORDED} revised. {REVIEW_EXPLANATION}",
        ]

    def test_without_records_each_signal_still_has_its_own_paragraph(self):
        assert saw_paragraphs(render(this_repo())) == [
            "**What we saw:** the most recent change an agent helped write is #10.",
            f"{SIGNAL_8} Every area of the code changed in the 90 days had one person working on "
            "it: none of the 3 areas had two or more.",
            f"{SIGNAL_10} Of the 10 pull requests a person approved, 4 were quick approvals: "
            f"{QUICK}",
        ]

    def test_no_reviewed_pull_requests_still_reads_under_signal_10(self):
        result = assess(REPOSITORY, WINDOW, prs(10), NO_CODEOWNERS, NO_LISTS)
        paragraphs = saw_paragraphs(render(result))
        assert paragraphs[0].startswith("**What we saw:** ")
        assert paragraphs[1].startswith(f"{SIGNAL_8} How many people worked on each area")
        assert paragraphs[2].startswith(SIGNAL_10)

    def test_removing_the_recorded_parts_gives_the_report_without_records(self, tmp_path):
        result = this_repo()
        with_records = report(tmp_path, result=result)
        stripped = re.sub(r"\n\*\*Recorded in conversation [^\n]*\n\n", "\n", with_records)
        stripped = re.sub(
            r"<details>\n<summary>Conversation records</summary>.*?</details>\n",
            "",
            stripped,
            flags=re.DOTALL,
        )
        without = re.sub(
            r"<details>\n<summary>Conversation records</summary>.*?</details>\n",
            "",
            render(result),
            flags=re.DOTALL,
        )
        assert stripped == without


# ---------------------------------------------------------------------------- when the line appears


class TestCountsAloneShowNoLine:
    def test_new_counts_for_signal_6(self, tmp_path):
        part = finding(
            report(tmp_path, result=this_repo(extra_without_tests=2)),
            "Changes arrive with tests (signal 6)",
        )
        assert f"{RECORDED} revised. {TESTS_EXPLANATION}\n" in part
        assert "Recorded when" not in part

    def test_new_counts_for_signals_2_4_5a_8_and_10(self, tmp_path):
        text = set_field(real_record(), "signal-2", "met", "9")
        text = set_field(text, "signal-5a", "total", "12")
        text = set_field(text, "signal-4", "prs", "[1, 42]")
        text = set_field(text, "signal-4", "people", "2")
        text = set_field(text, "review_depth", "quick_approvals", "1")
        text = set_field(text, "ownership_spread", "areas", "4")
        assert "Recorded when" not in report(tmp_path, text)

    def test_the_delegation_finding(self, tmp_path):
        result = assess(REPOSITORY, WINDOW, prs(10), NO_CODEOWNERS, NO_LISTS)
        text = build_records(result, RAN_AT)[0][1]
        text = fill(text, "delegation-unknown", "confirmed", "They use agents in their editors.")
        text = set_field(text, "delegation-unknown", "agent_involved", "1")
        out = report(tmp_path, set_field(text, "delegation-unknown", "merged", "8"), result)
        assert f"{RECORDED} confirmed. They use agents in their editors.\n" in out
        assert "Recorded when" not in out

    def test_the_enough_data_finding(self, tmp_path):
        result = assess(REPOSITORY, WINDOW, prs(2), NO_CODEOWNERS, NO_LISTS)
        text = build_records(result, RAN_AT)[0][1]
        text = fill(text, "enough-data", "revised", "Most work is elsewhere.")
        out = report(tmp_path, set_field(text, "enough-data", "merged", "1"), result)
        assert f"{RECORDED} revised. Most work is elsewhere.\n" in out
        assert "Recorded when" not in out


class TestWhatChangedInTheReport:
    def test_a_new_level(self, tmp_path):
        text = set_field(real_record(), "signal-6", "level", '"sharing"')
        part = finding(report(tmp_path, text), "Changes arrive with tests (signal 6)")
        assert (
            f"{RECORDED} revised. {TESTS_EXPLANATION} Recorded when the scan read this as "
            "Sharing; it now reads it as Practicing.\n"
        ) in part

    def test_unknown_then(self, tmp_path):
        text = set_field(real_record(), "signal-6", "status", '"unknown"\nmeets_sharing = ""')
        part = finding(report(tmp_path, text), "Changes arrive with tests (signal 6)")
        assert (
            "Recorded when the scan couldn't assess this; it now reads it as Practicing.\n"
        ) in part

    def test_signal_10_newly_raising_its_question(self, tmp_path):
        text = set_field(real_record(), "review_depth", "raises_question", "false")
        assert saw_paragraphs(report(tmp_path, text))[4] == (
            f"{RECORDED} revised. {REVIEW_EXPLANATION} Recorded when this didn't raise its "
            "question; it now does."
        )

    def test_signal_8_unknown_then(self, tmp_path):
        text = set_field(real_record(), "ownership_spread", "status", '"unknown"')
        assert saw_paragraphs(report(tmp_path, text))[2] == (
            f"{RECORDED} confirmed. Recorded when the scan couldn't assess this; it now can."
        )


class TestTheWording:
    def test_unchanged_has_no_line(self):
        same = {"status": "assessed", "level": "practicing"}
        assert recorded_line(outcome(then=same, now=same)) == f"{RECORDED} confirmed."

    def test_a_new_level(self):
        line = recorded_line(
            outcome(then={**ASSESSED, "level": "sharing"}, now={**ASSESSED, "level": "practicing"})
        )
        assert line.endswith(
            " Recorded when the scan read this as Sharing; it now reads it as Practicing."
        )

    def test_assessed_then_unknown_now(self):
        line = recorded_line(outcome(then={**ASSESSED, "level": "practicing"}, now=UNKNOWN))
        assert line.endswith(
            " Recorded when the scan read this as Practicing; it now can't assess it."
        )

    def test_unknown_then_assessed_now(self):
        line = recorded_line(outcome(then=UNKNOWN, now={**ASSESSED, "level": "practicing"}))
        assert line.endswith(
            " Recorded when the scan couldn't assess this; it now reads it as Practicing."
        )

    def test_unknown_then_assessed_now_without_a_level(self):
        now = {**ASSESSED, "raises_question": True}
        line = recorded_line(outcome(key="8", then=UNKNOWN, now=now))
        assert line.endswith(" Recorded when the scan couldn't assess this; it now can.")

    def test_signal_8_assessed_then_unknown_now(self):
        then = {**ASSESSED, "raises_question": True}
        line = recorded_line(outcome(key="8", then=then, now={**UNKNOWN, "raises_question": False}))
        assert line.endswith(" Recorded when the scan could assess this; it now can't assess it.")

    def test_signal_10_stops_raising_its_question(self):
        then = {**ASSESSED, "raises_question": True}
        now = {**ASSESSED, "raises_question": False}
        line = recorded_line(outcome(key="10", then=then, now=now))
        assert line.endswith(" Recorded when this raised its question; it no longer does.")

    def test_signal_8_starts_raising_its_question(self):
        then = {**ASSESSED, "raises_question": False}
        line = recorded_line(outcome(key="8", then=then, now={**ASSESSED, "raises_question": True}))
        assert line.endswith(" Recorded when this didn't raise its question; it now does.")
