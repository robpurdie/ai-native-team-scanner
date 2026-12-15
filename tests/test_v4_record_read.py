"""v4: reading conversation records back (decision 33). Reading only: what the record says beside
each finding, never a level. A record that can't be used stops the scan, naming the file and the
problem. A record for a team, or a finding, this scan doesn't find is listed, not an error.
"""

from datetime import date

import pytest

from scanner.v4.assessment import assess
from scanner.v4.record import build_records, can_overwrite, records_folder
from scanner.v4.record_read import RecordError, read_records
from tests.v4_helpers import NO_CODEOWNERS, NO_LISTS, WINDOW, codeowners, prs
from tests.v4_record_scenario import (
    LISTS,
    RAN_AT,
    REPOSITORY,
    REVIEW_EXPLANATION,
    TEAM,
    TESTS_EXPLANATION,
    blank_record,
    fill,
    real_record,
    save,
    section_bounds,
    set_field,
    this_repo,
)


def read(folder, result=None):
    return read_records(folder, result or this_repo())


def outcomes(recorded):
    assert len(recorded.teams) == 1
    return recorded.teams[0].outcomes


def error(folder, result=None) -> str:
    with pytest.raises(RecordError) as caught:
        read(folder, result)
    return str(caught.value)


# ---------------------------------------------------------------------------- matching


class TestMatching:
    def test_the_real_record_matches_its_team(self, tmp_path):
        save(tmp_path, "whole-repository.toml", real_record())
        recorded = read(tmp_path)
        assert recorded.folder == str(tmp_path)
        assert [(t.file, t.team) for t in recorded.teams] == [("whole-repository.toml", TEAM)]
        assert recorded.unmatched_teams == ()
        assert recorded.unmatched_findings == ()

    def test_each_outcome_by_signal(self, tmp_path):
        save(tmp_path, "whole-repository.toml", real_record())
        found = outcomes(read(tmp_path))
        assert {key: (o.outcome, o.explanation) for key, o in found.items()} == {
            "8": ("confirmed", ""),
            "10": ("revised", REVIEW_EXPLANATION),
            "4": ("confirmed", ""),
            "2": ("confirmed", ""),
            "5a": ("confirmed", ""),
            "6": ("revised", TESTS_EXPLANATION),
        }

    def test_the_date_is_the_records_ran_at(self, tmp_path):
        save(tmp_path, "r.toml", real_record())
        assert all(o.recorded_on == date(2026, 12, 15) for o in outcomes(read(tmp_path)).values())

    def test_a_blank_record_is_valid_and_shows_nothing(self, tmp_path):
        save(tmp_path, "r.toml", blank_record())
        recorded = read(tmp_path)
        assert [t.team for t in recorded.teams] == [TEAM]
        assert outcomes(recorded) == {}

    def test_an_explanation_without_an_outcome_shows_nothing(self, tmp_path):
        text = set_field(blank_record(), "signal-6", "explanation", '"Only an explanation."')
        save(tmp_path, "r.toml", text)
        assert outcomes(read(tmp_path)) == {}

    def test_a_team_this_scan_doesnt_find_is_listed(self, tmp_path):
        save(tmp_path, "r.toml", real_record())
        other = set_field(real_record(), "level", "outcome", '""')
        other = other.replace(f'team = "{TEAM}"', 'team = "@example-org/gone"')
        save(tmp_path, "gone.toml", other)
        recorded = read(tmp_path)
        assert [t.team for t in recorded.teams] == [TEAM]
        assert recorded.unmatched_teams == (("gone.toml", "@example-org/gone"),)

    def test_a_finding_this_scan_doesnt_produce_is_listed(self, tmp_path):
        text = real_record().replace('id = "signal-2"', 'id = "signal-11"')
        save(tmp_path, "r.toml", text)
        recorded = read(tmp_path)
        assert recorded.unmatched_findings == (("r.toml", TEAM, "signal-11"),)
        assert "2" not in outcomes(recorded)

    def test_only_toml_files_are_read(self, tmp_path):
        save(tmp_path, "r.toml", real_record())
        save(tmp_path, "notes.md", "Not a record.")
        assert len(read(tmp_path).teams) == 1

    def test_an_empty_folder_reads_nothing(self, tmp_path):
        recorded = read(tmp_path)
        assert recorded.teams == ()
        assert recorded.unmatched_teams == ()

    def test_records_are_read_in_file_name_order(self, tmp_path):
        result = this_repo()
        save(tmp_path, "b.toml", real_record(result).replace(TEAM, "@example-org/b"))
        save(tmp_path, "a.toml", real_record(result).replace(TEAM, "@example-org/a"))
        recorded = read(tmp_path, result)
        assert [f for f, _ in recorded.unmatched_teams] == ["a.toml", "b.toml"]

    def test_matches_each_team_of_several(self, tmp_path):
        pulls = prs(10, files=("api/a.py",)) + prs(10, start=20, files=("web/b.py",))
        result = assess(
            REPOSITORY,
            WINDOW,
            pulls,
            codeowners("api/ @example-org/api\nweb/ @example-org/web\n"),
            LISTS,
        )
        for name, text in build_records(result, RAN_AT):
            save(tmp_path, name, text)
        recorded = read(tmp_path, result)
        assert sorted(t.team for t in recorded.teams) == ["@example-org/api", "@example-org/web"]


# ---------------------------------------------------------------------------- then and now


class TestThenAndNow:
    def test_same_observations_mean_no_change(self, tmp_path):
        save(tmp_path, "r.toml", real_record())
        assert not any(o.changed for o in outcomes(read(tmp_path)).values())

    def test_new_counts_are_a_change(self, tmp_path):
        save(tmp_path, "r.toml", real_record())
        now = this_repo(extra_without_tests=2)
        found = outcomes(read(tmp_path, now))["6"]
        assert found.changed
        assert (found.then["met"], found.then["total"]) == (6, 10)
        assert (found.now["met"], found.now["total"]) == (6, 12)
        assert found.then["level"] == found.now["level"] == "practicing"

    def test_a_new_level_is_a_change(self, tmp_path):
        text = set_field(real_record(), "signal-6", "level", '"sharing"')
        save(tmp_path, "r.toml", text)
        found = outcomes(read(tmp_path))["6"]
        assert found.changed
        assert (found.then["level"], found.now["level"]) == ("sharing", "practicing")

    def test_a_new_status_is_a_change(self, tmp_path):
        text = set_field(real_record(), "signal-6", "status", '"unknown"\nmeets_sharing = ""')
        save(tmp_path, "r.toml", text)
        found = outcomes(read(tmp_path))["6"]
        assert found.changed
        assert (found.then["status"], found.now["status"]) == ("unknown", "assessed")

    def test_lists_of_pull_requests_are_never_compared(self, tmp_path):
        text = set_field(real_record(), "signal-6", "not_met", "[1, 2, 3, 99]")
        text = set_field(text, "review_depth", "quick", "[6, 7, 8, 9]")
        save(tmp_path, "r.toml", text)
        found = outcomes(read(tmp_path))
        assert not found["6"].changed
        assert not found["10"].changed

    def test_signal_4_compares_its_number_of_prs_and_people(self, tmp_path):
        same_count = set_field(real_record(), "signal-4", "prs", "[42]")
        save(tmp_path, "r.toml", same_count)
        assert not outcomes(read(tmp_path))["4"].changed
        more = set_field(real_record(), "signal-4", "prs", "[1, 42]")
        more = set_field(more, "signal-4", "people", "2")
        save(tmp_path, "r.toml", more)
        found = outcomes(read(tmp_path))["4"]
        assert found.changed
        assert (found.then["prs"], found.then["people"]) == (2, 2)
        assert (found.now["prs"], found.now["people"]) == (1, 1)

    def test_signals_8_and_10_compare_their_counts(self, tmp_path):
        text = set_field(real_record(), "review_depth", "quick_approvals", "2")
        text = set_field(text, "ownership_spread", "areas", "4")
        save(tmp_path, "r.toml", text)
        found = outcomes(read(tmp_path))
        assert (found["10"].then["met"], found["10"].now["met"]) == (2, 4)
        assert (found["10"].then["total"], found["10"].now["total"]) == (10, 10)
        assert (found["8"].then["total"], found["8"].now["total"]) == (4, 3)
        assert found["8"].changed and found["10"].changed


# ---------------------------------------------------------------------------- checks


class TestChecks:
    def test_not_toml(self, tmp_path):
        path = save(tmp_path, "r.toml", "outcome = \n")
        message = error(tmp_path)
        assert message.startswith(f"Can't use the record {path}: it isn't valid TOML")

    def test_not_utf8(self, tmp_path):
        path = tmp_path / "r.toml"
        path.write_bytes(b'team = "\xff"\n')
        assert error(tmp_path) == f"Can't use the record {path}: it isn't UTF-8 text."

    def test_another_format_version(self, tmp_path):
        path = save(
            tmp_path, "r.toml", real_record().replace("format_version = 1", "format_version = 2")
        )
        assert error(tmp_path) == (
            f"Can't use the record {path}: its format_version is 2, and this version of Aints "
            "reads format_version 1."
        )

    def test_another_repository(self, tmp_path):
        path = save(tmp_path, "r.toml", real_record(this_repo(repository="example-org/other")))
        assert error(tmp_path) == (
            f"Can't use the record {path}: it's for example-org/other, but this scan is of "
            f"{REPOSITORY}."
        )

    def test_the_same_team_twice(self, tmp_path):
        save(tmp_path, "a.toml", real_record())
        path = save(tmp_path, "b.toml", real_record())
        assert error(tmp_path) == (
            f"Can't use the record {path}: its team, {TEAM}, is the same as in a.toml."
        )

    @pytest.mark.parametrize(
        "where, field, value, allowed",
        [
            ("signal-6", "outcome", '"maybe"', "confirmed, revised or disproved"),
            ("review_depth", "outcome", '"agreed"', "confirmed, revised or disproved"),
            ("level", "outcome", '"revised"', "confirmed or changed"),
            ("level", "changed_to", '"expert"', "exploring, practicing or sharing"),
            ("comprehension", "level", '"high"', "exploring, practicing or sharing"),
            ("intent", "more_than_one_person", '"maybe"', "yes or no"),
            ("behavior", "covered_in_review", '"partly"', "yes or no"),
        ],
    )
    def test_a_value_outside_its_allowed_values(self, tmp_path, where, field, value, allowed):
        path = save(tmp_path, "r.toml", set_field(real_record(), where, field, value))
        message = error(tmp_path)
        assert message.startswith(f"Can't use the record {path}: ")
        assert f"is {value}" in message
        assert f"it can be {allowed}, or blank." in message

    def test_names_where_the_bad_value_is(self, tmp_path):
        save(tmp_path, "r.toml", set_field(real_record(), "signal-6", "outcome", '"maybe"'))
        assert 'outcome of finding "signal-6" is "maybe"' in error(tmp_path)
        save(tmp_path, "r.toml", set_field(real_record(), "review_depth", "outcome", '"x"'))
        assert 'comprehension.review_depth.outcome is "x"' in error(tmp_path)
        save(tmp_path, "r.toml", set_field(real_record(), "intent", "more_than_one_person", '"x"'))
        assert 'comprehension.intent.more_than_one_person is "x"' in error(tmp_path)

    def test_a_value_that_isnt_text(self, tmp_path):
        save(tmp_path, "r.toml", set_field(real_record(), "signal-6", "outcome", "true"))
        assert 'outcome of finding "signal-6" is true;' in error(tmp_path)

    def test_an_explanation_that_isnt_text(self, tmp_path):
        save(tmp_path, "r.toml", set_field(real_record(), "signal-6", "explanation", "3"))
        assert 'explanation of finding "signal-6" is 3; it must be text in quotes.' in error(
            tmp_path
        )

    def test_meets_sharing_is_yes_or_no(self, tmp_path):
        result = assess(REPOSITORY, WINDOW, prs(10), NO_CODEOWNERS, NO_LISTS)
        text = build_records(result, RAN_AT)[0][1]
        text = set_field(text, "delegation-unknown", "meets_sharing", '"sometimes"')
        save(tmp_path, "r.toml", text)
        assert 'meets_sharing of finding "delegation-unknown" is "sometimes"' in error(
            tmp_path, result
        )

    @pytest.mark.parametrize(
        "value",
        ['"people"', '"agents, written artifacts"', '"People, Agents"', '"people,agents"', '""'],
    )
    def test_understood_by_takes_any_of_its_values(self, tmp_path, value):
        save(tmp_path, "r.toml", set_field(real_record(), "intent", "understood_by", value))
        read(tmp_path)

    @pytest.mark.parametrize("value", ['"people, robots"', '"people,"', '"everyone"'])
    def test_understood_by_rejects_anything_else(self, tmp_path, value):
        save(tmp_path, "r.toml", set_field(real_record(), "intent", "understood_by", value))
        assert (
            f"comprehension.intent.understood_by is {value}; it can be any of people, agents or "
            "written artifacts, separated by commas, or blank."
        ) in error(tmp_path)

    def test_outcomes_ignore_case_and_spaces(self, tmp_path):
        save(tmp_path, "r.toml", fill(blank_record(), "signal-6", " Revised ", "Why."))
        assert outcomes(read(tmp_path))["6"].outcome == "revised"

    @pytest.mark.parametrize(
        "where, field, named",
        [
            ("level", "outcome", "level.outcome"),
            ("comprehension", "level", "comprehension.level"),
            (
                "implementation",
                "covered_in_review",
                "comprehension.implementation.covered_in_review",
            ),
            ("review_depth", "explanation", "comprehension.review_depth.explanation"),
            ("signal-6", "outcome", 'outcome of finding "signal-6"'),
        ],
    )
    def test_a_missing_coach_field(self, tmp_path, where, field, named):
        lines = real_record().split("\n")
        start, end = section_bounds(lines, where)
        lines = [
            line
            for i, line in enumerate(lines)
            if not (start <= i < end and line.startswith(f"{field} = "))
        ]
        path = save(tmp_path, "r.toml", "\n".join(lines))
        assert error(tmp_path) == f"Can't use the record {path}: it has no {named}."

    @pytest.mark.parametrize("field", ["repository", "team", "format_version", "ran_at"])
    def test_a_missing_header_field(self, tmp_path, field):
        lines = [line for line in real_record().split("\n") if not line.startswith(f"{field} = ")]
        path = save(tmp_path, "r.toml", "\n".join(lines))
        assert error(tmp_path) == f"Can't use the record {path}: it has no {field}."

    def test_a_finding_without_an_id(self, tmp_path):
        text = real_record().replace('id = "signal-2"\n', "")
        path = save(tmp_path, "r.toml", text)
        assert error(tmp_path) == f"Can't use the record {path}: a finding has no id."

    def test_the_same_finding_twice(self, tmp_path):
        text = real_record().replace('id = "signal-2"', 'id = "signal-6"')
        path = save(tmp_path, "r.toml", text)
        assert error(tmp_path) == (
            f'Can\'t use the record {path}: it has two findings with the id "signal-6".'
        )

    def test_signal_tables_without_coach_fields_need_none(self, tmp_path):
        # Signal 10 raised no question when recorded, so the scan wrote no outcome for it.
        lines = real_record().split("\n")
        start, end = section_bounds(lines, "review_depth")
        lines = [
            line.replace("raises_question = true", "raises_question = false")
            for i, line in enumerate(lines)
            if not (start <= i < end and line.split(" = ")[0] in ("outcome", "explanation"))
        ]
        save(tmp_path, "r.toml", "\n".join(lines))
        assert "10" not in outcomes(read(tmp_path))

    def test_the_folder_must_exist(self, tmp_path):
        missing = tmp_path / "nowhere"
        assert error(missing) == f"Can't read the records folder {missing}: it isn't a folder."

    def test_every_record_is_checked_before_any_is_used(self, tmp_path):
        save(tmp_path, "a.toml", real_record())
        save(tmp_path, "z.toml", "not toml at all = = =")
        with pytest.raises(RecordError):
            read(tmp_path)


# ---------------------------------------------------------------------------- written records


class TestWrittenRecords:
    def test_the_header_makes_no_claim_about_reading(self):
        text = blank_record()
        assert "# Give this folder to the next scan with --record." in text
        assert "doesn't read them back" not in text

    def test_a_record_with_the_old_header_isnt_overwritten(self):
        # The safe failure: an old blank record counts as edited, and a rerun stops.
        fresh = blank_record()
        old = fresh.replace(
            "# Give this folder to the next scan with --record.",
            "# This version of Aints writes records but doesn't read them back yet.",
        )
        assert not can_overwrite(old, fresh)

    def test_records_folder_is_unchanged(self):
        assert str(records_folder("results/v4.md")) == "results/v4-records"


# ---------------------------------------------------------------------------- less common records


def delegation_unknown_result():
    """People only, no declared AI involvement: the delegation-unknown finding."""
    return assess(REPOSITORY, WINDOW, prs(10), NO_CODEOWNERS, NO_LISTS)


class TestLessCommonRecords:
    def test_a_record_without_a_signal_table_reads_nothing_for_it(self, tmp_path):
        lines = real_record().split("\n")
        start, end = section_bounds(lines, "ownership_spread")
        save(tmp_path, "r.toml", "\n".join(lines[:start] + lines[end:]))
        found = outcomes(read(tmp_path))
        assert "8" not in found
        assert "10" in found

    def test_findings_that_arent_tables(self, tmp_path):
        lines = real_record().split("\n")
        start = lines.index("[[finding]]")
        path = save(
            tmp_path,
            "r.toml",
            "\n".join(lines[:start]).replace(
                "format_version = 1", 'format_version = 1\nfinding = "none"'
            ),
        )
        assert (
            error(tmp_path)
            == f"Can't use the record {path}: its findings aren't [[finding]] tables."
        )

    def test_ran_at_as_a_date(self, tmp_path):
        text = real_record().replace("ran_at = 2026-12-15T09:30:00-05:00", "ran_at = 2026-12-14")
        save(tmp_path, "r.toml", text)
        assert outcomes(read(tmp_path))["6"].recorded_on == date(2026, 12, 14)

    def test_ran_at_that_isnt_a_date(self, tmp_path):
        text = real_record().replace("ran_at = 2026-12-15T09:30:00-05:00", 'ran_at = "yesterday"')
        path = save(tmp_path, "r.toml", text)
        assert error(tmp_path) == (
            f'Can\'t use the record {path}: ran_at is "yesterday"; it must be a date and time.'
        )

    def test_a_team_that_isnt_text(self, tmp_path):
        text = real_record().replace(f'team = "{TEAM}"', "team = 7")
        path = save(tmp_path, "r.toml", text)
        assert (
            error(tmp_path) == f"Can't use the record {path}: team is 7; it must be text in quotes."
        )

    def test_a_record_that_cant_be_read(self, tmp_path):
        (tmp_path / "folder.toml").mkdir()
        message = error(tmp_path)
        assert message.startswith(
            f"Can't use the record {tmp_path / 'folder.toml'}: it can't be read ("
        )

    def test_the_delegation_finding(self, tmp_path):
        result = delegation_unknown_result()
        text = fill(build_records(result, RAN_AT)[0][1], "delegation-unknown", "confirmed")
        text = set_field(text, "delegation-unknown", "agent_involved", "2")
        save(tmp_path, "r.toml", text)
        found = outcomes(read(tmp_path, result))["delegation"]
        assert found.outcome == "confirmed"
        assert (found.then["agent_involved"], found.now["agent_involved"]) == (2, 0)
        assert found.changed
