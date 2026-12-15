"""v4: the report shows what each conversation recorded beside its finding (decision 33). It shows
outcomes only: levels, Where to start and every other part of the report stay as they are. A
coach's explanation is shown as plain text, never as markdown or HTML.
"""

import re

import pytest

from scanner.v4.assessment import assess
from scanner.v4.record import build_records
from scanner.v4.record_read import read_records
from scanner.v4.reporter import plain, render
from tests.v4_helpers import NO_CODEOWNERS, NO_LISTS, WINDOW, prs
from tests.v4_record_scenario import (
    RAN_AT,
    REPOSITORY,
    REVIEW_EXPLANATION,
    TESTS_EXPLANATION,
    blank_record,
    fill,
    real_record,
    save,
    section_bounds,
    set_field,
    this_repo,
)

RECORDED = "**Recorded in conversation (December 15, 2026):**"
UNKNOWN = '"unknown"\nmeets_sharing = ""'  # an unknown finding has meets_sharing
TESTS_SAW = "merged pull requests that changed code also added or changed tests"


def report(tmp_path, text=None, result=None):
    result = result or this_repo()
    folder = tmp_path / "records"
    save(folder, "whole-repository.toml", real_record() if text is None else text)
    return render(result, recorded=read_records(folder, result))


def finding(text: str, title: str) -> str:
    """One finding's part of the report, from its heading to the next."""
    return text.split(f"## {title}")[1].split("\n## ")[0].split("\n### ")[0]


def comprehension(text: str) -> str:
    return text.split("## 🧠 Comprehension")[1].split("\n## ")[0]


def saw(text: str) -> str:
    return next(
        line for line in comprehension(text).split("\n") if line.startswith("**What we saw:**")
    )


def without_records_section(text: str) -> str:
    return re.sub(
        r"<details>\n<summary>Conversation records</summary>.*?</details>\n",
        "",
        text,
        flags=re.DOTALL,
    )


# ---------------------------------------------------------------------------- findings


class TestFindings:
    def test_signal_6_shows_its_outcome_and_explanation_after_its_question(self, tmp_path):
        part = finding(report(tmp_path), "Changes arrive with tests (signal 6)")
        lines = [line for line in part.split("\n") if line]
        question = next(i for i, line in enumerate(lines) if line.startswith("💬 **Question:**"))
        assert lines[question + 1] == f"{RECORDED} revised. {TESTS_EXPLANATION}"
        assert lines[question + 2].startswith("**This team:**")

    def test_a_confirmed_outcome_without_explanation_ends_after_the_outcome(self, tmp_path):
        part = finding(report(tmp_path), "Agent changes pass their checks (signal 2)")
        assert f"\n{RECORDED} confirmed.\n" in part

    @pytest.mark.parametrize(
        "title",
        [
            "Agent instructions kept up to date (signal 4)",
            "Checks run on every change (signal 5a)",
        ],
    )
    def test_other_confirmed_findings(self, tmp_path, title):
        assert f"\n{RECORDED} confirmed.\n" in finding(report(tmp_path), title)

    def test_a_disproved_outcome(self, tmp_path):
        text = fill(blank_record(), "signal-6", "disproved", "Tests live in another repository.")
        part = finding(report(tmp_path, text), "Changes arrive with tests (signal 6)")
        assert f"{RECORDED} disproved. Tests live in another repository." in part

    def test_an_explanation_ending_without_a_stop_is_shown_as_typed(self, tmp_path):
        text = fill(blank_record(), "signal-6", "revised", "Docs-only changes need no tests")
        part = finding(report(tmp_path, text), "Changes arrive with tests (signal 6)")
        assert f"{RECORDED} revised. Docs-only changes need no tests\n" in part

    def test_a_blank_record_shows_nothing(self, tmp_path):
        assert "Recorded in conversation" not in report(tmp_path, blank_record())


# ---------------------------------------------------------------------------- signals 8 and 10


class TestComprehension:
    def test_signal_10_after_its_sentence(self, tmp_path):
        line = saw(report(tmp_path))
        assert line.endswith(
            f"with no comments from people. {RECORDED} revised. {REVIEW_EXPLANATION}"
        )

    def test_signal_8_after_its_sentence_before_signal_10s(self, tmp_path):
        line = saw(report(tmp_path))
        assert f"none of the 3 areas had two or more. {RECORDED} confirmed. Of the 10" in line

    def test_the_comprehension_level_stays_to_be_confirmed(self, tmp_path):
        part = comprehension(report(tmp_path))
        assert part.split("\n")[2].startswith("To be confirmed in conversation.")


# ---------------------------------------------------------------------------- then and now


class TestThenAndNow:
    def test_new_counts(self, tmp_path):
        text = report(tmp_path, result=this_repo(extra_without_tests=2))
        part = finding(text, "Changes arrive with tests (signal 6)")
        assert (
            f"{RECORDED} revised. {TESTS_EXPLANATION} Recorded when the scan saw 6 of 10 "
            f"{TESTS_SAW}, Practicing; it now sees 6 of 12 {TESTS_SAW}, Practicing."
        ) in part

    def test_no_change_no_line(self, tmp_path):
        assert "Recorded when the scan saw" not in report(tmp_path)

    def test_a_new_level(self, tmp_path):
        text = set_field(real_record(), "signal-6", "level", '"sharing"')
        part = finding(report(tmp_path, text), "Changes arrive with tests (signal 6)")
        assert (
            f"Recorded when the scan saw 6 of 10 {TESTS_SAW}, Sharing; it now sees 6 of 10 "
            f"{TESTS_SAW}, Practicing."
        ) in part

    def test_unknown_then(self, tmp_path):
        lines = set_field(real_record(), "signal-6", "status", UNKNOWN).split("\n")
        start, end = section_bounds(lines, "signal-6")
        counts = ("level = ", "met = ", "total = ", "not_met = ")
        lines = [
            line
            for i, line in enumerate(lines)
            if not (start <= i < end and line.startswith(counts))
        ]
        part = finding(report(tmp_path, "\n".join(lines)), "Changes arrive with tests (signal 6)")
        assert (
            f"Recorded when the scan saw an unknown reading; it now sees 6 of 10 {TESTS_SAW}, "
            "Practicing."
        ) in part

    def test_signal_2(self, tmp_path):
        text = set_field(real_record(), "signal-2", "met", "9")
        part = finding(report(tmp_path, text), "Agent changes pass their checks (signal 2)")
        assert (
            "Recorded when the scan saw checks ran and passed on 9 of 10 pull requests with "
            "declared AI involvement, Sharing; it now sees checks ran and passed on 10 of 10 pull "
            "requests with declared AI involvement, Sharing."
        ) in part

    def test_signal_5a(self, tmp_path):
        text = set_field(real_record(), "signal-5a", "total", "12")
        part = finding(report(tmp_path, text), "Checks run on every change (signal 5a)")
        assert (
            "Recorded when the scan saw checks ran on 10 of 12 merged pull requests, Sharing; it "
            "now sees checks ran on 10 of 10 merged pull requests, Sharing."
        ) in part

    def test_signal_4_counts_prs_and_people(self, tmp_path):
        text = set_field(real_record(), "signal-4", "prs", "[1, 42]")
        text = set_field(text, "signal-4", "people", "2")
        part = finding(report(tmp_path, text), "Agent instructions kept up to date (signal 4)")
        assert (
            "Recorded when the scan saw agent instructions changed in 2 pull requests by 2 "
            "people, Practicing; it now sees agent instructions changed in 1 pull request by 1 "
            "person, Practicing."
        ) in part

    def test_signal_10(self, tmp_path):
        text = set_field(real_record(), "review_depth", "quick_approvals", "1")
        assert (
            f"{RECORDED} revised. {REVIEW_EXPLANATION} Recorded when the scan saw 1 quick "
            "approval of 10 pull requests a person approved; it now sees 4 quick approvals of 10 "
            "pull requests a person approved."
        ) in saw(report(tmp_path, text))

    def test_signal_8(self, tmp_path):
        text = set_field(real_record(), "ownership_spread", "areas", "4")
        assert (
            f"{RECORDED} confirmed. Recorded when the scan saw 0 of 4 areas of the code with two "
            "or more people working on them; it now sees 0 of 3 areas of the code with two or "
            "more people working on them."
        ) in saw(report(tmp_path, text))


# ---------------------------------------------------------------------------- nothing else


class TestNothingElseChanges:
    def test_removing_the_recorded_parts_gives_the_report_without_records(self, tmp_path):
        result = this_repo()
        with_records = without_records_section(report(tmp_path, result=result))
        stripped = re.sub(r"\n\*\*Recorded in conversation [^\n]*\n\n", "\n", with_records)
        stripped = re.sub(
            r" \*\*Recorded in conversation \(December 15, 2026\):\*\* "
            r"(confirmed\.|revised\. [^.]*\.)",
            "",
            stripped,
        )
        assert stripped == without_records_section(render(result))

    def test_levels_and_where_to_start_stay(self, tmp_path):
        result = this_repo()
        before = render(result)
        after = report(tmp_path, result=result)
        for section in ("## At a glance", "## 💬 Where to start the conversation"):
            assert (
                before.split(section)[1].split("\n## ")[0]
                == after.split(section)[1].split("\n## ")[0]
            )

    def test_the_level_outcome_and_comprehension_left_blank_show_nothing(self, tmp_path):
        text = report(tmp_path)
        assert text.count("Recorded in conversation") == 6


# ---------------------------------------------------------------------------- shown safely


class TestShownSafely:
    @pytest.mark.parametrize(
        "typed, shown",
        [
            ("**bold**", r"\*\*bold\*\*"),
            ("[a link](https://example.com)", r"\[a link\](https://example.com)"),
            ("<script>alert(1)</script>", r"\<script\>alert(1)\</script\>"),
            ("</details>", r"\</details\>"),
            ("# heading", r"\# heading"),
            ("a | b", r"a \| b"),
            ("`code`", r"\`code\`"),
            ("_under_ ~strike~", r"\_under\_ \~strike\~"),
            ("back\\slash", r"back\\slash"),
            ("one\ntwo\r\nthree\tfour", "one two three four"),
            ("&lt;b&gt;", r"\&lt;b\&gt;"),
        ],
    )
    def test_markdown_and_html_are_escaped(self, tmp_path, typed, shown):
        text = fill(blank_record(), "signal-6", "revised", typed)
        part = finding(report(tmp_path, text), "Changes arrive with tests (signal 6)")
        assert f"{RECORDED} revised. {shown}\n" in part

    def test_an_explanation_cant_start_a_new_block(self, tmp_path):
        text = fill(blank_record(), "signal-6", "revised", "Fine.\n\n## Injected heading")
        out = report(tmp_path, text)
        assert "\n## Injected heading" not in out
        assert "Fine. \\#\\# Injected heading" in out


# ---------------------------------------------------------------------------- how this scan works


def records_section(text: str) -> str:
    return text.split("<summary>Conversation records</summary>")[1].split("</details>")[0]


class TestConversationRecordsSection:
    def test_names_the_folder_and_each_match(self, tmp_path):
        section = records_section(report(tmp_path))
        assert f"Read from the records folder {plain(str(tmp_path / 'records'))}." in section
        assert "- whole-repository.toml: Whole repository (no owners named)" in section
        assert "Not matched" not in section

    def test_lists_what_didnt_match(self, tmp_path):
        result = this_repo()
        folder = tmp_path / "records"
        save(folder, "r.toml", real_record().replace('id = "signal-2"', 'id = "signal-11"'))
        gone = blank_record().replace(
            'team = "Whole repository (no owners named)"', 'team = "@example-org/gone"'
        )
        save(folder, "gone.toml", gone)
        section = records_section(render(result, recorded=read_records(folder, result)))
        assert "Not matched:" in section
        assert "- gone.toml: the team @example-org/gone, which this scan didn't find" in section
        assert (
            "- r.toml: the finding signal-11 for Whole repository (no owners named), which this "
            "scan didn't produce"
        ) in section

    def test_an_empty_folder(self, tmp_path):
        result = this_repo()
        folder = tmp_path / "records"
        folder.mkdir()
        section = records_section(render(result, recorded=read_records(folder, result)))
        assert f"Read from the records folder {plain(str(folder))}. It held no records." in section

    def test_without_records(self):
        section = records_section(render(this_repo()))
        assert "No conversation records were read." in section
        assert "--record" in section

    def test_file_names_are_shown_safely(self, tmp_path):
        result = this_repo()
        folder = tmp_path / "records"
        save(folder, "my_team.toml", real_record())
        section = records_section(render(result, recorded=read_records(folder, result)))
        assert r"- my\_team.toml: " in section

    def test_comes_last_under_how_this_scan_works(self, tmp_path):
        text = report(tmp_path)
        assert text.index("<summary>File patterns used</summary>") < text.index(
            "<summary>Conversation records</summary>"
        )
        assert text.rstrip().endswith("</details>")


# ---------------------------------------------------------------------------- less common findings


class TestLessCommonFindings:
    def test_the_delegation_finding(self, tmp_path):
        result = assess(REPOSITORY, WINDOW, prs(10), NO_CODEOWNERS, NO_LISTS)
        text = build_records(result, RAN_AT)[0][1]
        text = fill(text, "delegation-unknown", "confirmed", "They use agents in their editors.")
        text = set_field(text, "delegation-unknown", "agent_involved", "1")
        text = set_field(text, "delegation-unknown", "merged", "8")
        out = report(tmp_path, text, result)
        assert (
            f"{RECORDED} confirmed. They use agents in their editors. Recorded when the scan saw 1 "
            "of 8 merged pull requests with declared AI involvement; it now sees 0 of 10 merged "
            "pull requests with declared AI involvement."
        ) in out

    def test_the_enough_data_finding(self, tmp_path):
        result = assess(REPOSITORY, WINDOW, prs(2), NO_CODEOWNERS, NO_LISTS)
        text = build_records(result, RAN_AT)[0][1]
        text = fill(text, "enough-data", "revised", "Most work is elsewhere.")
        text = set_field(text, "enough-data", "merged", "1")
        assert (
            f"{RECORDED} revised. Most work is elsewhere. Recorded when the scan saw 1 merged pull "
            "request; it now sees 2 merged pull requests."
        ) in report(tmp_path, text, result)

    def test_signal_4_recorded_without_its_counts(self, tmp_path):
        lines = real_record().split("\n")
        start, end = section_bounds(lines, "signal-4")
        lines = [
            line
            for i, line in enumerate(lines)
            if not (start <= i < end and line.startswith(("prs = ", "people = ")))
        ]
        part = finding(
            report(tmp_path, "\n".join(lines)), "Agent instructions kept up to date (signal 4)"
        )
        assert (
            "Recorded when the scan saw Practicing; it now sees agent instructions changed in 1 "
            "pull request by 1 person, Practicing."
        ) in part

    def test_a_reading_without_counts_or_level(self, tmp_path):
        lines = real_record().split("\n")
        start, end = section_bounds(lines, "signal-6")
        lines = [
            line
            for i, line in enumerate(lines)
            if not (start <= i < end and line.startswith(("level = ", "met = ", "total = ")))
        ]
        part = finding(report(tmp_path, "\n".join(lines)), "Changes arrive with tests (signal 6)")
        assert "Recorded when the scan saw a reading without counts; it now sees 6 of 10" in part
