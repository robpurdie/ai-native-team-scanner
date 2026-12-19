"""v4: the record's Comprehension layers count only people's understanding (#78, decision 34). Each
asks whether whoever directed or approved the change understands it, and how many people on the
team do. Records in formats 1 and 2 asked who understood it, agents and written artifacts
included: those answers are shown as recorded, and nothing is assumed from them.
"""

import tomllib

import pytest

from scanner.v4.assessment import assess
from scanner.v4.record import FORMAT_VERSION, build_records, can_overwrite, is_blank
from scanner.v4.record_read import RecordError, read_records
from scanner.v4.reporter import render
from tests.v4_helpers import NO_CODEOWNERS, WINDOW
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

LAYERS = ("intent", "behavior", "implementation")
FIELDS = ("director_or_approver_understands", "people_who_understand", "covered_in_review")
OLD_FIELDS = ("understood_by", "more_than_one_person", "covered_in_review")
TITLE = "**Layers recorded in conversation (December 15, 2026):**"
OLD_NOTE = (
    "Recorded before the record asked about whoever directed or approved the change, so whether "
    "they understand it isn't known. Only people's understanding counts toward Comprehension, not "
    "that of agents or written artifacts."
)


def answer(text, layer, *values, fields=FIELDS):
    for field, value in zip(fields, values):
        text = set_field(text, layer, field, f'"{value}"')
    return text


def report(folder, text):
    result = this_repo()
    save(folder, "r.toml", text)
    return render(result, recorded=read_records(folder, result))


def error(folder, text) -> str:
    path = save(folder, "r.toml", text)
    with pytest.raises(RecordError) as caught:
        read_records(folder, this_repo())
    return str(caught.value).removeprefix(f"Can't use the record {path}: ")


def shown(text: str) -> list:
    """What follows the layers' title, up to the end of the Comprehension section."""
    section = text.split("## 🧠 Comprehension")[1].split("\n## ")[0]
    assert section.count(TITLE) == 1
    return [line for line in section.split(TITLE)[1].split("\n") if line]


# ---------------------------------------------------------------------------- written


class TestWritten:
    def test_each_layer_asks_only_about_people(self):
        record = tomllib.loads(blank_record())
        assert record["format_version"] == FORMAT_VERSION == 3
        for layer in LAYERS:
            assert record["comprehension"][layer] == dict.fromkeys(FIELDS, "")
        assert "understood_by" not in blank_record()

    def test_comments_say_what_each_field_takes(self):
        text = blank_record()
        for comment in (
            'director_or_approver_understands = ""  # yes or no: does whoever directed or '
            "approved #10 understand this layer?",
            'people_who_understand = ""             # none, one or more than one: people on the '
            "team, not agents or documents",
            'covered_in_review = ""                 # yes or no: did the team\'s review of #10 '
            "cover this layer?",
        ):
            assert text.count(comment) == 3

    def test_without_a_pull_request_to_anchor_it(self):
        result = assess(REPOSITORY, WINDOW, [], NO_CODEOWNERS, LISTS)
        ((_, text),) = build_records(result, RAN_AT)
        assert "does whoever directed or approved the change discussed understand" in text


# ---------------------------------------------------------------------------- shown


class TestShown:
    def test_every_answer(self, tmp_path):
        text = answer(real_record(), "intent", "yes", "more than one", "yes")
        text = answer(text, "behavior", "yes", "one", "no")
        text = answer(text, "implementation", "no", "none", "no")
        assert shown(report(tmp_path, text)) == [
            "- **Intent:** whoever directed or approved the change understands it; more than one "
            "person on the team understands it; the team's review covered it.",
            "- **Behavior:** whoever directed or approved the change understands it; one person on "
            "the team understands it; the team's review didn't cover it.",
            "- **Implementation:** whoever directed or approved the change doesn't understand it; "
            "nobody on the team understands it; the team's review didn't cover it.",
        ]

    def test_only_what_was_answered(self, tmp_path):
        text = answer(real_record(), "behavior", "", "one", "")
        assert shown(report(tmp_path, text)) == [
            "- **Behavior:** one person on the team understands it."
        ]

    def test_nothing_answered_shows_nothing(self, tmp_path):
        assert "Layers recorded" not in report(tmp_path, real_record())

    def test_follows_the_recorded_level(self, tmp_path):
        text = set_field(real_record(), "comprehension", "level", '"practicing"')
        text = report(tmp_path, answer(text, "intent", "yes", "one", "yes"))
        assert text.index("Comprehension is Practicing.") < text.index(TITLE)
        assert text.index(TITLE) < text.index("## 🔍 Questions to explore")

    def test_the_layers_never_set_the_level(self, tmp_path):
        text = real_record()
        for layer in LAYERS:
            text = answer(text, layer, "yes", "more than one", "yes")
        save(tmp_path, "r.toml", text)
        (team,) = read_records(tmp_path, this_repo()).teams
        assert team.comprehension_level == ""
        assert ":** Comprehension is " not in report(tmp_path, text)

    def test_values_ignore_case_and_spaces(self, tmp_path):
        text = answer(real_record(), "intent", " Yes ", "More than one", "YES")
        assert "more than one person on the team" in shown(report(tmp_path, text))[0]


# ---------------------------------------------------------------------------- mistakes


@pytest.mark.parametrize("layer", LAYERS)
class TestMistakesNameTheField:
    @pytest.mark.parametrize(
        "field, value, allowed",
        [
            ("director_or_approver_understands", "agents", "yes or no"),
            ("people_who_understand", "agents", "none, one or more than one"),
            ("people_who_understand", "people, agents", "none, one or more than one"),
            ("covered_in_review", "partly", "yes or no"),
        ],
    )
    def test_anything_but_people_is_refused(self, tmp_path, layer, field, value, allowed):
        text = set_field(real_record(), layer, field, f'"{value}"')
        assert error(tmp_path, text) == (
            f'comprehension.{layer}.{field} is "{value}"; it can be {allowed}, or blank.'
        )

    @pytest.mark.parametrize("field", FIELDS)
    def test_a_missing_field(self, tmp_path, layer, field):
        lines = real_record().split("\n")
        start, end = section_bounds(lines, layer)
        kept = [
            line
            for i, line in enumerate(lines)
            if not (start <= i < end and line.startswith(f"{field} = "))
        ]
        assert error(tmp_path, "\n".join(kept)) == f"it has no comprehension.{layer}.{field}."


# ---------------------------------------------------------------------------- formats 1 and 2


@pytest.mark.parametrize("version", [1, 2])
class TestOlderFormats:
    def old(self, version, layer, *values):
        return answer(filled_old_record(version), layer, *values, fields=OLD_FIELDS)

    def test_answers_are_shown_as_recorded_with_what_doesnt_count(self, tmp_path, version):
        text = self.old(version, "intent", "people, written artifacts", "yes", "yes")
        text = answer(text, "implementation", "Agents", "no", "no", fields=OLD_FIELDS)
        assert shown(report(tmp_path, text)) == [
            "- **Intent:** recorded as understood by people and written artifacts; more than one "
            "person understands it; the team's review covered it.",
            "- **Implementation:** recorded as understood by agents; no more than one person "
            "understands it; the team's review didn't cover it.",
            OLD_NOTE,
        ]

    def test_nothing_is_assumed_about_who_directed_or_approved_it(self, tmp_path, version):
        text = self.old(version, "intent", "people", "yes", "yes")
        save(tmp_path, "r.toml", text)
        (team,) = read_records(tmp_path, this_repo()).teams
        (layer,) = team.layers
        assert (layer.director_or_approver, layer.people) == ("", "")

    @pytest.mark.parametrize(
        "value", ["people", "agents, written artifacts", "People, Agents", "people,agents", ""]
    )
    def test_understood_by_takes_any_of_its_values(self, tmp_path, version, value):
        save(tmp_path, "r.toml", self.old(version, "intent", value))
        (team,) = read_records(tmp_path, this_repo()).teams
        assert len(team.layers) == (1 if value else 0)

    @pytest.mark.parametrize("value", ["people, robots", "people,", "everyone"])
    def test_understood_by_rejects_anything_else(self, tmp_path, version, value):
        assert error(tmp_path, self.old(version, "intent", value)) == (
            f'comprehension.intent.understood_by is "{value}"; it can be any of people, agents or '
            "written artifacts, separated by commas, or blank."
        )

    def test_more_than_one_person_is_yes_or_no(self, tmp_path, version):
        assert error(tmp_path, self.old(version, "intent", "", "maybe")) == (
            'comprehension.intent.more_than_one_person is "maybe"; it can be yes or no, or blank.'
        )

    def test_every_finding_still_reads(self, tmp_path, version):
        save(tmp_path / "old", "r.toml", filled_old_record(version))
        save(tmp_path / "new", "r.toml", real_record())
        (old,) = read_records(tmp_path / "old", this_repo()).teams
        (new,) = read_records(tmp_path / "new", this_repo()).teams
        assert old.outcomes == new.outcomes
        assert len(old.outcomes) == 6

    def test_only_a_blank_one_can_be_replaced(self, version):
        blank = blank_old_record(version)
        assert is_blank(blank) and can_overwrite(blank, blank_record())
        for field in OLD_FIELDS:
            assert not can_overwrite(set_field(blank, "intent", field, '"x"'), blank_record())


class TestFormat2Levels:
    def test_each_dimensions_outcome_still_reads(self, tmp_path):
        text = set_field(filled_old_record(2), "level.engineering", "outcome", '"confirmed"')
        assert "- **Engineering Practices:** confirmed as Practicing." in report(tmp_path, text)


class TestOverwriting:
    @pytest.mark.parametrize("layer", LAYERS)
    @pytest.mark.parametrize("field", FIELDS)
    def test_each_coach_field_counts_as_filled_in(self, layer, field):
        assert not is_blank(set_field(blank_record(), layer, field, '"x"'))
