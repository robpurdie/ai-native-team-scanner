"""v4: the record holds a level outcome for each dimension, not for the team as a whole (#74,
decision 36), and the report shows what was recorded. Records written before that (format 1) hold
one outcome for the whole team: it's shown as it was recorded, and never applied to a dimension.
"""

import tomllib
from datetime import date

import pytest

from scanner.v4.assessment import assess
from scanner.v4.models import DELEGATION, ENGINEERING
from scanner.v4.record import FORMAT_VERSION, build_records, can_overwrite, is_blank
from scanner.v4.record_read import RecordError, read_records
from scanner.v4.reporter import render
from tests.v4_helpers import NO_CODEOWNERS, NO_LISTS, WINDOW, prs
from tests.v4_old_records import blank_old_record, filled_old_record
from tests.v4_record_scenario import (
    LISTS,
    RAN_AT,
    REPOSITORY,
    blank_record,
    real_record,
    save,
    section_bounds,
    set_field,
    this_repo,
)

TITLE = "**Levels recorded in conversation (December 15, 2026):**"
WHY = "Agent changes are merged before anyone on the team reviews them."
NOT_APPLIED = "Recorded before each dimension had its own level, so it isn't applied to either one."


def record_level(text, dimension, outcome, changed_to="", explanation=""):
    where = f"level.{dimension}"
    text = set_field(text, where, "outcome", f'"{outcome}"')
    text = set_field(text, where, "changed_to", f'"{changed_to}"')
    return set_field(text, where, "explanation", f'"{explanation}"')


def team(folder, text, result=None):
    save(folder, "r.toml", text)
    (found,) = read_records(folder, result or this_repo()).teams
    return found


def error(folder, text) -> str:
    path = save(folder, "r.toml", text)
    with pytest.raises(RecordError) as caught:
        read_records(folder, this_repo())
    message = str(caught.value)
    assert message.startswith(f"Can't use the record {path}: ")
    return message.removeprefix(f"Can't use the record {path}: ")


def report(folder, text, result=None):
    result = result or this_repo()
    save(folder, "r.toml", text)
    return render(result, recorded=read_records(folder, result))


def block(text: str) -> list:
    """The bullets under the recorded levels' title."""
    assert text.count(TITLE) == 1
    lines = text.split(TITLE)[1].split("\n")[2:]
    return lines[: lines.index("")]


# ---------------------------------------------------------------------------- written


class TestWritten:
    def level(self, result):
        return tomllib.loads(blank_record(result))["level"]

    def test_the_format_is_newer_than_1(self):
        assert tomllib.loads(blank_record())["format_version"] == FORMAT_VERSION > 1

    def test_a_table_for_each_dimension_and_no_overall_level(self):
        level = self.level(this_repo())
        assert level == {
            "delegation": {
                "reported": "practicing",
                "outcome": "",
                "changed_to": "",
                "explanation": "",
            },
            "engineering": {
                "reported": "practicing",
                "outcome": "",
                "changed_to": "",
                "explanation": "",
            },
        }
        assert "overall" not in blank_record()

    def test_unknown_delegation(self):
        level = self.level(assess(REPOSITORY, WINDOW, prs(10), NO_CODEOWNERS, NO_LISTS))
        assert level["delegation"]["reported"] == "unknown"
        assert level["engineering"]["reported"] == "exploring"

    def test_not_enough_data(self):
        level = self.level(assess(REPOSITORY, WINDOW, prs(3), NO_CODEOWNERS, LISTS))
        assert [level[d]["reported"] for d in ("delegation", "engineering")] == ["none", "none"]

    def test_comments_say_what_each_field_takes(self):
        text = blank_record()
        assert text.count('outcome = ""      # confirmed or changed') == 2
        assert (
            text.count(
                'changed_to = ""   # exploring, practicing or sharing; only when outcome is changed'
            )
            == 2
        )
        assert (
            text.count('explanation = ""  # why, never who said it; needed when outcome is changed')
            == 2
        )


# ---------------------------------------------------------------------------- read


class TestRead:
    def test_each_dimensions_own_outcome(self, tmp_path):
        text = record_level(real_record(), "delegation", "changed", "exploring", WHY)
        text = record_level(text, "engineering", "confirmed")
        delegation, engineering = team(tmp_path, text).levels
        assert (delegation.dimension, engineering.dimension) == (DELEGATION, ENGINEERING)
        assert (delegation.outcome, delegation.reported, delegation.changed_to) == (
            "changed",
            "practicing",
            "exploring",
        )
        assert delegation.explanation == WHY
        assert (engineering.outcome, engineering.changed_to) == ("confirmed", "")
        assert delegation.recorded_on == date(2026, 12, 15)

    def test_only_one_dimension_recorded(self, tmp_path):
        levels = team(tmp_path, record_level(real_record(), "engineering", "confirmed")).levels
        assert [level.dimension for level in levels] == [ENGINEERING]

    def test_left_blank_reads_nothing(self, tmp_path):
        found = team(tmp_path, real_record())
        assert found.levels == ()
        assert found.comprehension_level == ""

    def test_the_comprehension_level(self, tmp_path):
        text = set_field(real_record(), "comprehension", "level", '"Practicing"')
        assert team(tmp_path, text).comprehension_level == "practicing"

    def test_values_ignore_case_and_spaces(self, tmp_path):
        text = record_level(real_record(), "delegation", " Changed ", " Exploring ", WHY)
        (level,) = team(tmp_path, text).levels
        assert (level.outcome, level.changed_to) == ("changed", "exploring")


# ---------------------------------------------------------------------------- mistakes


@pytest.mark.parametrize("dimension", ["delegation", "engineering"])
class TestMistakesNameTheField:
    def test_an_outcome_outside_its_values(self, tmp_path, dimension):
        text = set_field(real_record(), f"level.{dimension}", "outcome", '"revised"')
        assert error(tmp_path, text) == (
            f'level.{dimension}.outcome is "revised"; it can be confirmed or changed, or blank.'
        )

    def test_a_level_outside_its_values(self, tmp_path, dimension):
        text = set_field(real_record(), f"level.{dimension}", "changed_to", '"expert"')
        assert error(tmp_path, text) == (
            f'level.{dimension}.changed_to is "expert"; it can be exploring, practicing or '
            "sharing, or blank."
        )

    def test_changed_without_the_new_level(self, tmp_path, dimension):
        text = record_level(real_record(), dimension, "changed", "", WHY)
        assert error(tmp_path, text) == (
            f"level.{dimension}.changed_to is blank; it's needed when level.{dimension}.outcome "
            'is "changed".'
        )

    @pytest.mark.parametrize("explanation", ["", "   "])
    def test_changed_without_an_explanation(self, tmp_path, dimension, explanation):
        text = record_level(real_record(), dimension, "changed", "sharing", explanation)
        assert error(tmp_path, text) == (
            f"level.{dimension}.explanation is blank; it's needed when level.{dimension}.outcome "
            'is "changed".'
        )

    @pytest.mark.parametrize("outcome", ["", "confirmed"])
    def test_a_new_level_without_changed(self, tmp_path, dimension, outcome):
        text = record_level(real_record(), dimension, outcome, "sharing", WHY)
        assert error(tmp_path, text) == (
            f'level.{dimension}.changed_to is "sharing", but level.{dimension}.outcome isn\'t '
            '"changed".'
        )

    def test_an_explanation_that_isnt_text(self, tmp_path, dimension):
        text = set_field(real_record(), f"level.{dimension}", "explanation", "3")
        assert error(tmp_path, text) == (
            f"level.{dimension}.explanation is 3; it must be text in quotes."
        )

    def test_a_reported_level_the_scan_never_writes(self, tmp_path, dimension):
        text = set_field(real_record(), f"level.{dimension}", "reported", '"high"')
        assert error(tmp_path, text).startswith(f'level.{dimension}.reported is "high"; ')

    @pytest.mark.parametrize("field", ["reported", "outcome", "changed_to", "explanation"])
    def test_a_missing_field(self, tmp_path, dimension, field):
        lines = real_record().split("\n")
        start, end = section_bounds(lines, f"level.{dimension}")
        kept = [
            line
            for i, line in enumerate(lines)
            if not (start <= i < end and line.startswith(f"{field} = "))
        ]
        assert error(tmp_path, "\n".join(kept)) == f"it has no level.{dimension}.{field}."

    def test_a_missing_table(self, tmp_path, dimension):
        lines = real_record().split("\n")
        start, end = section_bounds(lines, f"level.{dimension}")
        text = "\n".join(lines[:start] + lines[end:])
        assert error(tmp_path, text).startswith(f"it has no level.{dimension}.")


# ---------------------------------------------------------------------------- shown


class TestShown:
    def test_changed_shows_the_explanation_recorded_with_it(self, tmp_path):
        text = record_level(real_record(), "delegation", "changed", "exploring", WHY)
        assert block(report(tmp_path, text)) == [
            f"- **AI Delegation & Governance:** changed from Practicing to Exploring. {WHY}"
        ]

    def test_confirmed_with_and_without_an_explanation(self, tmp_path):
        text = record_level(real_record(), "delegation", "confirmed")
        text = record_level(text, "engineering", "confirmed", explanation="Tests come first.")
        assert block(report(tmp_path, text)) == [
            "- **AI Delegation & Governance:** confirmed as Practicing.",
            "- **Engineering Practices:** confirmed as Practicing. Tests come first.",
        ]

    def test_sits_after_comprehension_and_before_the_findings(self, tmp_path):
        text = report(tmp_path, record_level(real_record(), "delegation", "confirmed"))
        comprehension = text.index("## 🧠 Comprehension")
        assert comprehension < text.index(TITLE) < text.index("## 🔍 Questions to explore")

    def test_nothing_recorded_shows_no_block(self, tmp_path):
        assert "Levels recorded in conversation" not in report(tmp_path, real_record())

    def test_says_when_the_scan_now_reads_another_level(self, tmp_path):
        text = set_field(real_record(), "level.engineering", "reported", '"exploring"')
        text = record_level(text, "engineering", "confirmed")
        assert block(report(tmp_path, text)) == [
            "- **Engineering Practices:** confirmed as Exploring. The scan now reads it as "
            "Practicing."
        ]

    def test_unknown_then_and_now(self, tmp_path):
        unknown_now = assess(REPOSITORY, WINDOW, prs(10), NO_CODEOWNERS, NO_LISTS)
        text = record_level(blank_record(unknown_now), "delegation", "changed", "sharing", WHY)
        assert block(report(tmp_path, text, unknown_now)) == [
            f"- **AI Delegation & Governance:** changed from Unknown to Sharing. {WHY}"
        ]
        text = record_level(real_record(), "delegation", "confirmed")
        assert block(report(tmp_path, text, unknown_now)) == [
            "- **AI Delegation & Governance:** confirmed as Practicing. The scan now can't assess "
            "it."
        ]

    def test_no_level_then_and_now(self, tmp_path):
        too_few = assess(REPOSITORY, WINDOW, prs(3), NO_CODEOWNERS, NO_LISTS)
        text = record_level(blank_record(too_few), "engineering", "changed", "exploring", WHY)
        assert block(report(tmp_path, text, too_few)) == [
            f"- **Engineering Practices:** changed from no level to Exploring. {WHY}"
        ]
        text = record_level(real_record(), "engineering", "confirmed")
        assert block(report(tmp_path, text, too_few)) == [
            "- **Engineering Practices:** confirmed as Practicing. The scan now gives it no level."
        ]

    def test_an_explanation_is_plain_text(self, tmp_path):
        text = record_level(real_record(), "delegation", "changed", "sharing", "<b>*Why*</b>")
        assert "\\<b\\>\\*Why\\*\\</b\\>" in block(report(tmp_path, text))[0]

    def test_the_comprehension_level(self, tmp_path):
        text = set_field(real_record(), "comprehension", "level", '"sharing"')
        shown = report(tmp_path, text)
        section = shown.split("## 🧠 Comprehension")[1].split("\n## ")[0]
        assert section.split("\n")[2].startswith("To be confirmed in conversation.")
        assert (
            "\n**Recorded in conversation (December 15, 2026):** Comprehension is Sharing. This "
            "version shows what was recorded, but doesn't use it to set the level.\n"
        ) in section

    def test_nothing_else_in_the_report_changes(self, tmp_path):
        text = record_level(real_record(), "delegation", "changed", "exploring", WHY)
        with_levels, without = report(tmp_path, text), report(tmp_path, real_record())
        lines = with_levels.split("\n")
        start = lines.index(TITLE)
        assert "\n".join(lines[:start] + lines[start + 4 :]) == without


# ---------------------------------------------------------------------------- records in format 1


class TestFormat1:
    def test_every_finding_still_reads(self, tmp_path):
        old = team(tmp_path / "old", filled_old_record(1))
        new = team(tmp_path / "new", real_record())
        assert old.outcomes == new.outcomes
        assert len(old.outcomes) == 6

    @pytest.mark.parametrize(
        "outcome, changed_to, shown",
        [
            ("confirmed", "", "confirmed as Practicing"),
            ("changed", "exploring", "changed from Practicing to Exploring"),
            ("changed", "", "changed from Practicing, without saying to which level"),
            ("confirmed", "sharing", "confirmed as Practicing, with Sharing as its new level"),
            ("", "sharing", "no outcome, with Sharing as its new level"),
        ],
    )
    def test_the_whole_teams_outcome_is_shown_as_recorded(
        self, tmp_path, outcome, changed_to, shown
    ):
        text = set_field(filled_old_record(1), "level", "outcome", f'"{outcome}"')
        text = set_field(text, "level", "changed_to", f'"{changed_to}"')
        assert block(report(tmp_path, text)) == [
            f"- **The team's level as a whole:** {shown}. {NOT_APPLIED}"
        ]
        assert [level.dimension for level in team(tmp_path, text).levels] == [""]

    def test_the_comprehension_level(self, tmp_path):
        text = set_field(filled_old_record(1), "comprehension", "level", '"exploring"')
        assert team(tmp_path, text).comprehension_level == "exploring"

    def test_without_a_level_outcome_shows_no_block(self, tmp_path):
        assert "Levels recorded in conversation" not in report(tmp_path, filled_old_record(1))

    @pytest.mark.parametrize(
        "field, value, allowed",
        [
            ("outcome", '"revised"', "confirmed or changed"),
            ("changed_to", '"expert"', "exploring, practicing or sharing"),
        ],
    )
    def test_a_mistake_names_the_field(self, tmp_path, field, value, allowed):
        text = set_field(filled_old_record(1), "level", field, value)
        assert error(tmp_path, text) == (
            f"level.{field} is {value}; it can be {allowed}, or blank."
        )

    def test_reading_never_changes_the_file(self, tmp_path):
        path = save(tmp_path, "r.toml", filled_old_record(1))
        before = path.read_bytes()
        read_records(tmp_path, this_repo())
        assert path.read_bytes() == before

    def test_an_overall_level_that_isnt_text_is_left_out(self, tmp_path):
        text = set_field(filled_old_record(1), "level", "overall", "3")
        text = set_field(text, "level", "outcome", '"confirmed"')
        assert block(report(tmp_path, text)) == [
            f"- **The team's level as a whole:** confirmed. {NOT_APPLIED}"
        ]


class TestOverwriting:
    def test_a_blank_older_record_can_be_replaced(self):
        assert is_blank(blank_old_record(1))
        assert can_overwrite(blank_old_record(1), blank_record())

    @pytest.mark.parametrize(
        "field, value", [("outcome", '"confirmed"'), ("changed_to", '"sharing"')]
    )
    def test_a_filled_in_older_record_never_is(self, field, value):
        text = set_field(blank_old_record(1), "level", field, value)
        assert not can_overwrite(text, blank_record())

    @pytest.mark.parametrize("dimension", ["delegation", "engineering"])
    @pytest.mark.parametrize("field", ["outcome", "changed_to", "explanation"])
    def test_each_new_coach_field_counts_as_filled_in(self, dimension, field):
        text = set_field(blank_record(), f"level.{dimension}", field, '"x"')
        assert not is_blank(text)
        assert not can_overwrite(text, blank_record())

    def test_a_table_from_another_format_is_the_coachs(self):
        text = blank_old_record(1).replace("format_version = 1", "format_version = 2")
        assert not can_overwrite(text, blank_record())

    def test_an_unknown_format_is_never_replaced(self):
        text = blank_record().replace(f"format_version = {FORMAT_VERSION}", "format_version = 99")
        assert not can_overwrite(text, blank_record())


class TestSeveralTeams:
    def test_each_record_the_scan_writes_reads_back(self, tmp_path):
        result = this_repo()
        for name, text in build_records(result, RAN_AT):
            save(tmp_path, name, text)
        assert len(read_records(tmp_path, result).teams) == 1
