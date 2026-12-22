"""v4: the pre-filled conversation record for each team (decision 33). Writing only: reading a
record back is not built yet.
"""

import tomllib
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from scanner.v4.assessment import assess
from scanner.v4.models import AccountLists, AgentConfigSource, CiResult
from scanner.v4.record import build_records, file_names, is_blank, records_folder, toml_string
from scanner.v4.reporter import render, team_findings
from scanner.v4.thresholds import REVIEW_DEPTH
from tests.v4_helpers import (
    MERGED_AT,
    NO_CODEOWNERS,
    WINDOW,
    assess_teams,
    codeowners,
    pr,
    prs,
    review,
)

EST = timezone(timedelta(hours=-5))
RAN_AT = datetime(2026, 12, 14, 16, 31, 7, 123456, tzinfo=EST)
WITH_TESTS = ("src/app.py", "tests/test_app.py")
CHECKED = MERGED_AT - timedelta(hours=1)
PASSED = (CiResult("check runs", "ci", CHECKED, CHECKED, "success"),)
LISTS = AccountLists(agent_accounts=frozenset({"agent-xyz"}), machine_accounts=frozenset())

COACH_LAYER_FIELDS = (
    "director_or_approver_understands",
    "people_who_understand",
    "covered_in_review",
)
EXPLANATION_COMMENT = (
    "# the team's explanation, never who said it. Write it to make sense on its own: the report "
    "shows it beside its finding"
)
# What signals 8 and 10 add to their tables for the coach (signal 10's expected values below).
NEW_FIELDS = (
    "raises_question",
    "hypothesis",
    "would_prove_wrong",
    "question",
    "outcome",
    "explanation",
)


def checked(count, start=1, **kwargs):
    """PRs whose CI was read, ran and passed, arriving with tests."""
    return prs(
        count,
        start=start,
        files=WITH_TESTS,
        ci_times=(CHECKED,),
        ci_unread=(),
        ci_results=PASSED,
        **kwargs,
    )


def sharing_team():
    """Agent PRs with passing checks and tests: signals 2, 5a and 6 at Sharing; signal 4 unknown,
    because the repository's files weren't read.
    """
    return assess(
        "example-org/example-repo", WINDOW, checked(10, author="agent-xyz"), NO_CODEOWNERS, LISTS
    )


def delegation_unknown_team():
    """People only, CI unread, no tests: AI Delegation & Governance unknown, 5a unknown."""
    return assess("example-org/example-repo", WINDOW, prs(10), NO_CODEOWNERS, LISTS)


def records(result, commit="494a8a2", local_changes=False):
    return build_records(result, RAN_AT, commit=commit, local_changes=local_changes)


def only_record(result, **kwargs):
    built = records(result, **kwargs)
    assert len(built) == 1
    return built[0][1]


def parsed(result, **kwargs):
    return tomllib.loads(only_record(result, **kwargs))


# ---------------------------------------------------------------------------- reads back


class TestReadsBack:
    @pytest.mark.parametrize(
        "result",
        [
            pytest.param(sharing_team(), id="sharing"),
            pytest.param(delegation_unknown_team(), id="delegation-unknown"),
            pytest.param(assess("o/r", WINDOW, prs(3), NO_CODEOWNERS, LISTS), id="not-enough-data"),
            pytest.param(assess("o/r", WINDOW, [], NO_CODEOWNERS, LISTS), id="no-prs"),
        ],
    )
    def test_every_record_parses(self, result):
        for _, text in records(result):
            tomllib.loads(text)
        for _, text in records(result, commit=None):
            tomllib.loads(text)

    def test_one_record_per_team(self):
        teams = {"@org/a": prs(10), "@org/b": prs(10, start=100)}
        built = records(assess_teams(teams, LISTS))
        assert [name for name, _ in built] == ["org-a.toml", "org-b.toml"]
        assert [tomllib.loads(text)["team"] for _, text in built] == ["@org/a", "@org/b"]

    def test_owners_in_codeowners_dont_get_records_of_their_own(self):
        source = codeowners("/a/ @org/a\n/b/ @org/b\n")
        pulls = prs(10, files=("a/x.py",)) + prs(10, start=100, files=("b/x.py",))
        built = records(assess("o/r", WINDOW, pulls, source, LISTS))
        assert [name for name, _ in built] == ["whole-repository.toml"]
        assert tomllib.loads(built[0][1])["team"] == "Whole repository"


# ---------------------------------------------------------------------------- header


class TestHeader:
    def test_header_values(self):
        record = parsed(sharing_team())
        assert record["format_version"] == 3
        assert record["recorded_by"] == "coach"
        assert record["repository"] == "example-org/example-repo"
        assert record["team"] == "Whole repository"
        assert record["window_start"] == WINDOW.start_date.date()
        assert record["window_end"] == WINDOW.end_date.date()
        assert isinstance(record["window_start"], date)

    def test_ran_at_is_the_run_lines_moment(self):
        ran_at = parsed(sharing_team())["ran_at"]
        assert ran_at == RAN_AT.replace(microsecond=0)
        assert ran_at.utcoffset() == timedelta(hours=-5)

    def test_commit_and_local_changes(self):
        record = parsed(sharing_team(), local_changes=True)
        assert record["aints_commit"] == "494a8a2"
        assert record["aints_local_changes"] is True
        assert parsed(sharing_team())["aints_local_changes"] is False

    def test_without_a_commit_both_are_left_out(self):
        record = parsed(sharing_team(), commit=None)
        assert "aints_commit" not in record
        assert "aints_local_changes" not in record

    def test_says_it_has_no_names_and_where_to_keep_it(self):
        text = only_record(sharing_team())
        assert "never who said it" in text
        assert "private repository" in text


# ---------------------------------------------------------------------------- level


class TestLevel:
    def test_what_the_scan_reported(self):
        level = parsed(sharing_team())["level"]
        assert "overall" not in level
        assert level["delegation"]["reported"] == "practicing"
        assert level["engineering"]["reported"] == "practicing"

    def test_delegation_unknown(self):
        level = parsed(delegation_unknown_team())["level"]
        assert level["delegation"]["reported"] == "unknown"
        assert level["engineering"]["reported"] == "exploring"
        assert "overall" not in level

    def test_no_level_with_too_few_prs(self):
        level = parsed(assess("o/r", WINDOW, prs(3), NO_CODEOWNERS, LISTS))["level"]
        assert {name: table["reported"] for name, table in level.items()} == {
            "delegation": "none",
            "engineering": "none",
        }

    @pytest.mark.parametrize("dimension", ["delegation", "engineering"])
    def test_coach_fields_blank(self, dimension):
        level = parsed(sharing_team())["level"][dimension]
        assert level["outcome"] == ""
        assert level["changed_to"] == ""
        assert level["explanation"] == ""

    def test_allowed_values_in_comments(self):
        text = only_record(sharing_team())
        assert text.count('outcome = ""      # confirmed or changed') == 2
        assert text.count('changed_to = ""   # exploring, practicing or sharing') == 2


# ---------------------------------------------------------------------------- comprehension


class TestComprehension:
    def test_anchor_and_coach_level(self):
        comprehension = parsed(sharing_team())["comprehension"]
        assert comprehension["anchor_pr"] == 10
        assert comprehension["anchor_agent_involved"] is True
        assert comprehension["level"] == ""

    def test_anchor_without_ai_involvement(self):
        comprehension = parsed(delegation_unknown_team())["comprehension"]
        assert comprehension["anchor_agent_involved"] is False

    def test_no_anchor(self):
        comprehension = parsed(assess("o/r", WINDOW, [], NO_CODEOWNERS, LISTS))["comprehension"]
        assert "anchor_pr" not in comprehension

    def test_three_layers_each_with_three_blank_fields(self):
        comprehension = parsed(sharing_team())["comprehension"]
        for layer in ("intent", "behavior", "implementation"):
            assert comprehension[layer] == dict.fromkeys(COACH_LAYER_FIELDS, "")

    def test_layer_comments(self):
        text = only_record(sharing_team())
        assert "# Why was the change made?" in text
        assert "none, one or more than one: people on the team, not agents or documents" in text
        assert "did the team's review of #10 cover this layer?" in text

    def test_not_in_the_findings_list(self):
        ids = [f["id"] for f in parsed(sharing_team())["finding"]]
        assert not any("comprehension" in i for i in ids)

    def test_signal_8_and_10_counts_named_for_what_they_count(self):
        pulls = checked(10, author="agent-xyz", reviews=(review("carol-dev"),))
        comprehension = parsed(assess("o/r", WINDOW, pulls, NO_CODEOWNERS, LISTS))["comprehension"]
        spread = comprehension["ownership_spread"]
        depth = comprehension["review_depth"]
        assert {"status", "areas_with_two_or_more_people", "areas"} <= set(spread)
        assert set(spread) <= {"status", "areas_with_two_or_more_people", "areas", *NEW_FIELDS}
        assert set(depth) <= {"status", "quick_approvals", "reviewed_prs", "quick", *NEW_FIELDS}
        for observed in (spread, depth):
            assert "met" not in observed and "total" not in observed

    def test_signal_8_values(self):
        source = codeowners("/a/ @org/a\n")
        pulls = prs(5, files=("a/x.py",), reviews=()) + prs(
            5, start=10, files=("a/y.py",), author="bob-dev", reviews=()
        )
        group = parsed(assess("o/r", WINDOW, pulls, source, LISTS))
        spread = group["comprehension"]["ownership_spread"]
        assert spread == {
            "status": "assessed",
            "areas_with_two_or_more_people": 1,
            "areas": 1,
            "raises_question": False,
        }

    def test_signal_10_values(self):
        big = (("src/app.py", 300, 0),)
        quick = [
            pr(
                n,
                file_lines=big,
                reviews=(review("carol-dev", submitted_at=MERGED_AT),),
                head_committed_at=MERGED_AT - timedelta(minutes=1),
                comments=(),
            )
            for n in (1, 2)
        ]
        depth = parsed(assess("o/r", WINDOW, quick, NO_CODEOWNERS, LISTS))["comprehension"][
            "review_depth"
        ]
        assert depth == {
            "status": "assessed",
            "quick_approvals": 2,
            "reviewed_prs": 2,
            "quick": [1, 2],
            "raises_question": True,
            "hypothesis": REVIEW_DEPTH.hypothesis,
            "would_prove_wrong": REVIEW_DEPTH.would_prove_wrong,
            "question": REVIEW_DEPTH.question,
            "outcome": "",
            "explanation": "",
        }

    def test_unknown_signals_have_no_counts(self):
        comprehension = parsed(delegation_unknown_team())["comprehension"]
        counts = {
            "areas_with_two_or_more_people",
            "areas",
            "quick_approvals",
            "reviewed_prs",
            "quick",
        }
        for table in ("ownership_spread", "review_depth"):
            assert comprehension[table]["status"] == "unknown"
            assert not counts & set(comprehension[table])


# ---------------------------------------------------------------------------- findings


def lower_first(text):
    return text[:1].lower() + text[1:]


class TestFindings:
    def test_ids_match_the_reports_findings_in_order(self):
        result = sharing_team()
        ids = [f["id"] for f in parsed(result)["finding"]]
        assert ids == [
            "signal-1",
            "signal-4",
            "signal-5b",
            "signal-5c",
            "signal-2",
            "signal-5a",
            "signal-6",
        ]
        assert len(ids) == len(set(ids))

    def test_delegation_unknown_and_unknown_signal_ids(self):
        ids = [f["id"] for f in parsed(delegation_unknown_team())["finding"]]
        assert ids[0] == "delegation-unknown"
        assert "signal-5a" in ids and "signal-6" in ids
        assert len(ids) == len(set(ids))

    def test_not_enough_data(self):
        findings = parsed(assess("o/r", WINDOW, prs(3), NO_CODEOWNERS, LISTS))["finding"]
        assert [f["id"] for f in findings] == ["enough-data"]
        assert findings[0]["merged"] == 3

    @pytest.mark.parametrize("result", [sharing_team(), delegation_unknown_team()])
    def test_texts_are_the_reports_word_for_word(self, result):
        text = render(result)
        positions = []
        for finding in parsed(result)["finding"]:
            heading = f"### {finding['title']}\n"
            assert heading in text
            positions.append(text.index(heading))
            block = text[text.index(heading) :].split("\n### ")[0]
            assert f"**What it might mean:** {lower_first(finding['hypothesis'])}" in block
            wrong = lower_first(finding["would_prove_wrong"])
            assert f"**What would prove it wrong:** {wrong}" in block
            assert f"💬 **Question:** {finding['question']}" in block
        assert positions == sorted(positions)

    def test_whats_working_is_included_with_the_spotlight(self):
        findings = {f["id"]: f for f in parsed(sharing_team())["finding"]}
        assert findings["signal-2"]["section"] == "working"
        assert findings["signal-4"]["section"] == "explore"
        assert "advice would you give a team" in findings["signal-2"]["question"]

    def test_rate_signal_observed_values(self):
        pulls = checked(9, author="agent-xyz") + [
            pr(
                10,
                "agent-xyz",
                files=("src/app.py",),
                ci_times=(CHECKED,),
                ci_unread=(),
                ci_results=PASSED,
            )
        ]
        findings = {
            f["id"]: f
            for f in parsed(assess("o/r", WINDOW, pulls, NO_CODEOWNERS, LISTS))["finding"]
        }
        tests = findings["signal-6"]
        assert (tests["status"], tests["level"]) == ("assessed", "sharing")
        assert (tests["met"], tests["total"], tests["not_met"]) == (9, 10, [10])

    def test_unknown_signal_has_no_level(self):
        findings = {f["id"]: f for f in parsed(delegation_unknown_team())["finding"]}
        assert findings["signal-5a"]["status"] == "unknown"
        assert "level" not in findings["signal-5a"]

    def test_delegation_unknown_observed_values(self):
        finding = parsed(delegation_unknown_team())["finding"][0]
        assert finding["status"] == "unknown"
        assert (finding["agent_involved"], finding["merged"]) == (0, 10)

    def test_signal_4_observed_values(self):
        pulls = checked(10, author="agent-xyz")
        pulls[0] = replace(
            pulls[0], files=("AGENTS.md",), reviews=(review("carol-dev"),), reviews_unread=False
        )
        found = AgentConfigSource(status="found", paths=("AGENTS.md",))
        result = assess("o/r", WINDOW, pulls, NO_CODEOWNERS, LISTS, agent_config=found)
        finding = next(f for f in parsed(result)["finding"] if f["id"] == "signal-4")
        assert finding["status"] == "assessed"
        assert finding["level"] == "practicing"
        assert finding["prs"] == [1]
        assert finding["people"] == 1

    def test_coach_fields_blank(self):
        for finding in parsed(delegation_unknown_team())["finding"]:
            assert finding["outcome"] == ""
            assert finding["explanation"] == ""

    def test_meets_sharing_only_on_unknowns(self):
        for result in (sharing_team(), delegation_unknown_team()):
            for finding in parsed(result)["finding"]:
                unknown = finding["status"] == "unknown"
                assert ("meets_sharing" in finding) is unknown, finding["id"]
                if unknown:
                    assert finding["meets_sharing"] == ""

    def test_explanation_comment_above_every_explanation(self):
        lines = only_record(delegation_unknown_team()).splitlines()
        # The level tables' explanations carry their own comment, on the same line.
        own = 'explanation = ""  # why, never who said it; needed when outcome is changed'
        explanations = [
            i for i, line in enumerate(lines) if line.startswith("explanation =") and line != own
        ]
        assert explanations
        for i in explanations:
            assert lines[i - 1] == EXPLANATION_COMMENT

    def test_leaves_out_repository_wide_findings(self):
        result = assess(
            "o/r", WINDOW, prs(10) + [pr(99, "dependabot[bot]", is_bot=True)], NO_CODEOWNERS, LISTS
        )
        titles = " ".join(f["title"] for f in parsed(result)["finding"])
        assert "counted as people" not in titles
        assert "bots" not in titles.lower()
        assert "ownership" not in titles.lower()

    def test_team_findings_follow_the_report(self):
        result = sharing_team()
        findings = team_findings(result, result.groups[0])
        assert [(f.key, f.section) for f in findings] == [
            ("1", "explore"),
            ("4", "explore"),
            ("5b", "explore"),
            ("5c", "explore"),
            ("2", "working"),
            ("5a", "working"),
            ("6", "working"),
        ]


class TestCoachFields:
    def test_every_blank_field_has_its_allowed_values_in_a_comment(self):
        for result in (sharing_team(), delegation_unknown_team()):
            lines = only_record(result).splitlines()
            for i, line in enumerate(lines):
                if line.endswith('= ""') or ' = ""  ' in line or ' = "" ' in line:
                    assert "#" in line or lines[i - 1].startswith("#"), line

    def test_no_coach_field_is_filled_in(self):
        record = parsed(delegation_unknown_team())
        values = [
            record["level"][dimension][field]
            for dimension in ("delegation", "engineering")
            for field in ("outcome", "changed_to", "explanation")
        ]
        values.append(record["comprehension"]["level"])
        for layer in ("intent", "behavior", "implementation"):
            values += [record["comprehension"][layer][f] for f in COACH_LAYER_FIELDS]
        for finding in record["finding"]:
            values += [finding["outcome"], finding["explanation"], finding.get("meets_sharing", "")]
        assert set(values) == {""}


# ---------------------------------------------------------------------------- no names


class TestNoUsernames:
    LOGINS = ("alice-dev", "bob-dev", "carol-dev", "agent-xyz", "dependabot[bot]")

    def scan(self):
        source = codeowners("/src/ @org/platform\n")
        files = ("src/app.py", "src/tests/test_app.py")
        pulls = (
            checked(6, author="agent-xyz", reviews=(review("carol-dev"),), title="Fix for bob-dev")
            + prs(4, start=20, author="alice-dev", files=files, reviews=(review("bob-dev"),))
            + [pr(30, "bob-dev", files=(".claude/settings.json",), reviews=(review("carol-dev"),))]
            + [pr(31, "dependabot[bot]", is_bot=True, files=files)]
        )
        found = AgentConfigSource(status="found", paths=(".claude/settings.json",))
        return assess("example-org/example-repo", WINDOW, pulls, source, LISTS, agent_config=found)

    def test_the_test_data_does_name_people(self):
        result = self.scan()
        assert {"alice-dev", "bob-dev", "carol-dev"} <= set(result.people)
        assert "alice-dev" in render(result)

    def test_no_login_outside_repository_and_team(self):
        for _, text in records(self.scan()):
            tomllib.loads(text)
            rest = "\n".join(
                line
                for line in text.splitlines()
                if not line.startswith(("repository = ", "team = "))
            )
            for login in self.LOGINS:
                assert login not in rest, login


# ---------------------------------------------------------------------------- strings


TRICKY = [
    'say "hello"',
    "back\\slash and \\n literally",
    "line one\nline two",
    "tab\there",
    "nul\x00 and del\x7f and bell\x07",
    "café — naïve 🙂",
    "",
]


class TestTomlString:
    @pytest.mark.parametrize("text", TRICKY)
    def test_round_trips(self, text):
        assert tomllib.loads(f"x = {toml_string(text)}")["x"] == text

    def test_non_ascii_written_as_is(self):
        assert toml_string("café") == '"café"'

    def test_a_record_with_tricky_names_round_trips(self):
        result = sharing_team()
        name = 'Team "Ünïcode" \\ back — 🙂\tend'
        result = replace(result, repository='org/"repo"\\é')
        result.groups[0].name = name
        record = parsed(result)
        assert record["repository"] == 'org/"repo"\\é'
        assert record["team"] == name


# ---------------------------------------------------------------------------- file names


class TestFileNames:
    @pytest.mark.parametrize(
        "name, expected",
        [
            ("@org/platform-team", "org-platform-team.toml"),
            ("Whole repository (no owners named)", "whole-repository-no-owners-named.toml"),
            ("@org/a @org/b", "org-a-org-b.toml"),
            ("Équipe Données", "equipe-donnees.toml"),
            ("@@@", "team.toml"),
            ("🙂", "team.toml"),
            (
                "Ownership unknown (CODEOWNERS couldn't be read)",
                "ownership-unknown-codeowners-couldn-t-be-read.toml",
            ),
        ],
    )
    def test_safe_names(self, name, expected):
        assert file_names([name]) == [expected]

    def test_long_names_are_cut(self):
        (name,) = file_names(["a" * 200])
        assert name == "a" * 80 + ".toml"

    def test_cut_never_ends_in_a_dash(self):
        (name,) = file_names(["a" * 79 + " b"])
        assert name == "a" * 79 + ".toml"

    def test_collisions_get_a_suffix_in_order(self):
        assert file_names(["@org/a_b", "@org/a-b", "@org/a.b"]) == [
            "org-a-b.toml",
            "org-a-b-2.toml",
            "org-a-b-3.toml",
        ]

    def test_suffix_skips_another_teams_name(self):
        assert file_names(["@org/a_b", "@org/a-b", "org-a-b-2"]) == [
            "org-a-b.toml",
            "org-a-b-3.toml",
            "org-a-b-2.toml",
        ]

    def test_empty_names_collide_too(self):
        assert file_names(["!!", "??"]) == ["team.toml", "team-2.toml"]


class TestRecordsFolder:
    @pytest.mark.parametrize(
        "report, folder",
        [
            ("results/v4.md", "results/v4-records"),
            ("out/report", "out/report-records"),
            ("a/b/c.report.md", "a/b/c.report-records"),
            ("v4.md", "v4-records"),
        ],
    )
    def test_named_after_the_report(self, report, folder):
        assert records_folder(report) == Path(folder)


# ---------------------------------------------------------------------------- blank or filled


class TestIsBlank:
    def text(self):
        return only_record(delegation_unknown_team())

    def test_a_fresh_record_is_blank(self):
        assert is_blank(self.text())
        assert is_blank(only_record(sharing_team()))

    @pytest.mark.parametrize(
        "old, new",
        [
            ('outcome = ""      # confirmed or changed', 'outcome = "confirmed"'),
            ('changed_to = ""', 'changed_to = "sharing"'),
            ('level = ""  # exploring', 'level = "practicing"  # exploring'),
            (
                'director_or_approver_understands = ""',
                'director_or_approver_understands = "yes"',
            ),
            ('people_who_understand = ""', 'people_who_understand = "one"'),
            ('covered_in_review = ""', 'covered_in_review = "no"'),
            ('explanation = ""', 'explanation = "They pair on it."'),
            ('meets_sharing = ""', 'meets_sharing = "yes"'),
            ('outcome = ""      # confirmed, revised', 'outcome = "revised"  # confirmed, revised'),
        ],
    )
    def test_any_coach_field_filled_in(self, old, new):
        text = self.text()
        assert old in text, old
        assert not is_blank(text.replace(old, new, 1))

    def test_whitespace_only_counts_as_filled_in(self):
        assert not is_blank(self.text().replace('explanation = ""', 'explanation = " "', 1))

    def test_a_field_that_isnt_a_string(self):
        assert not is_blank(self.text().replace('changed_to = ""', "changed_to = 3", 1))

    def test_a_missing_coach_field(self):
        assert not is_blank(self.text().replace('changed_to = ""', "", 1))

    def test_invalid_toml(self):
        assert not is_blank(self.text() + "\nthis is = = not toml\n")
        assert not is_blank("")
