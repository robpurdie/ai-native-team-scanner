"""v4: the report shows what each conversation recorded beside its finding (decision 33). It shows
outcomes only: levels, Where to start and every other part of the report stay as they are. A
coach's explanation is shown as plain text, never as markdown or HTML.
"""

import re

import pytest

from scanner.v4.record_read import read_records
from scanner.v4.reporter import render
from tests.v4_record_scenario import (
    TESTS_EXPLANATION,
    blank_record,
    fill,
    real_record,
    save,
    this_repo,
)

RECORDED = "**Recorded in conversation (December 15, 2026):**"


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
        assert question + 2 == len(lines)
        this_team = next(i for i, line in enumerate(lines) if line.startswith("**This team:**"))
        assert this_team < question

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
    def test_the_comprehension_level_stays_to_be_confirmed(self, tmp_path):
        part = comprehension(report(tmp_path))
        assert part.split("\n")[2].startswith("To be confirmed in conversation.")


# ---------------------------------------------------------------------------- nothing else


class TestNothingElseChanges:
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
        assert "Read from the records folder records." in section
        assert str(tmp_path) not in section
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
        assert "Read from the records folder records. It held no records." in section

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
