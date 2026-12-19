"""v4: a team roster in the configuration, loaded and checked (#86, decision 38). How it's used to
attribute pull requests to teams is in test_v4_attribution.py (#87).
"""

from pathlib import Path
from unittest.mock import Mock

import pytest

from scanner.v4 import cli
from scanner.v4.assessment import assess
from scanner.v4.config import load_account_lists, load_roster
from scanner.v4.models import TeamSource
from scanner.v4.reporter import render
from tests.v4_helpers import (
    NO_CODEOWNERS,
    NO_LISTS,
    WINDOW,
    WINDOW_END,
    load_recorded,
    mock_repo,
    prs,
)

ROOT = Path(__file__).parent.parent

ACCOUNTS = """
agent_accounts = ["agent-example"]
machine_accounts = ["release-robot"]
"""
VALID = """
[[teams]]
name = "Payments"
members = ["octo-ana", "octo-ben"]

[[teams]]
name = "Search"
members = ["octo-ben", "octo-cy"]

[primary_teams]
octo-ben = "Search"
"""
NO_PRIMARY = VALID.split("[primary_teams]")[0]


@pytest.fixture
def load(tmp_path):
    """Load a roster from TOML text, with the account lists from the same text."""

    def _load(text):
        path = tmp_path / "config.toml"
        path.write_text(text, encoding="utf-8")
        return load_roster(path, load_account_lists(path))

    return _load


@pytest.fixture
def problem(load):
    """The message an invalid roster gives."""

    def _problem(text):
        with pytest.raises(ValueError) as error:
            load(text)
        return str(error.value)

    return _problem


def team(members, name='"Payments"'):
    return f"[[teams]]\nname = {name}\nmembers = {members}\n"


class TestValidRoster:
    def test_teams_and_each_persons_one_team(self, load):
        roster = load(ACCOUNTS + VALID)
        assert roster.teams == ("Payments", "Search")
        assert roster.team_of == {
            "octo-ana": "Payments",
            "octo-ben": "Search",  # on both teams: only the primary is used
            "octo-cy": "Search",
        }

    def test_logins_and_primary_team_names_ignore_case(self, load):
        text = VALID.replace('"octo-ben", "octo-cy"', '"Octo-Ben", "octo-cy"')
        text = text.replace('octo-ben = "Search"', 'OCTO-BEN = "search"')
        roster = load(text)
        assert roster.team_of["octo-ben"] == "Search"
        assert set(roster.team_of) == {"octo-ana", "octo-ben", "octo-cy"}

    def test_someone_listed_twice_on_one_team_needs_no_primary(self, load):
        assert load(team('["octo-ana", "Octo-Ana"]')).team_of == {"octo-ana": "Payments"}

    def test_a_primary_for_someone_on_one_team_is_allowed(self, load):
        text = team('["octo-ana"]') + '[primary_teams]\nocto-ana = "Payments"\n'
        assert load(text).team_of == {"octo-ana": "Payments"}

    def test_a_team_of_one_person_is_a_team(self, load):
        assert load(team('["octo-ana"]')).teams == ("Payments",)


class TestNoRoster:
    def test_no_configuration(self):
        assert load_roster(None, NO_LISTS) is None

    @pytest.mark.parametrize("text", ["", ACCOUNTS, "teams = []\n"])
    def test_a_configuration_without_teams(self, load, text):
        assert load(text) is None

    def test_this_repository_has_none(self):
        path = ROOT / "aints.toml"
        assert load_roster(path, load_account_lists(path)) is None


class TestInvalidRoster:
    def test_a_team_with_no_members(self, problem):
        message = problem(team("[]"))
        assert "Payments" in message and "no members" in message

    def test_a_team_with_members_left_out(self, problem):
        message = problem('[[teams]]\nname = "Payments"\n')
        assert "Payments" in message and "no members" in message

    @pytest.mark.parametrize("second", ['"Payments"', '"payments"', '" Payments "'])
    def test_two_teams_with_the_same_name(self, problem, second):
        message = problem(team('["octo-ana"]') + team('["octo-cy"]', second))
        assert "two teams" in message and "payments" in message.lower()

    def test_two_teams_and_no_primary(self, problem):
        message = problem(NO_PRIMARY)
        assert "octo-ben (Payments, Search)" in message
        assert "primary_teams" in message
        assert "octo-ana" not in message and "octo-cy" not in message

    def test_everyone_missing_a_primary_is_named(self, problem):
        message = problem(NO_PRIMARY.replace('"octo-cy"', '"octo-ana"'))
        assert "octo-ana (Payments, Search)" in message
        assert "octo-ben (Payments, Search)" in message

    @pytest.mark.parametrize(
        "login, named",
        [
            ("octo-ana", "Search"),  # a real team, but not theirs
            ("octo-ana", "Checkout"),  # no such team
            ("octo-dee", "Payments"),  # on no team
        ],
    )
    def test_a_primary_naming_a_team_theyre_not_on(self, problem, login, named):
        message = problem(VALID + f'{login} = "{named}"\n')
        assert login in message and named in message and "not on" in message

    def test_a_primary_with_no_teams_at_all(self, problem):
        message = problem('[primary_teams]\nocto-ana = "Payments"\n')
        assert "octo-ana" in message and "not on" in message

    def test_two_primaries_for_one_login_in_different_case(self, problem):
        message = problem(VALID + 'Octo-Ben = "Payments"\n')
        assert "octo-ben" in message and "more than once" in message

    @pytest.mark.parametrize(
        "login", ["agent-example", "Agent-Example", "release-robot", "copilot", "example[bot]"]
    )
    def test_an_agent_or_machine_account(self, problem, login):
        message = problem(ACCOUNTS + team(f'["octo-ana", "{login}"]'))
        assert login.lower() in message and "Payments" in message
        assert "agent or machine account" in message
        assert "octo-ana" not in message


class TestRosterFormat:
    @pytest.mark.parametrize("text", ['teams = "Payments"', 'teams = ["Payments"]', "teams = 3"])
    def test_teams_must_be_tables(self, problem, text):
        assert "[[teams]]" in problem(text)

    @pytest.mark.parametrize("name", ['""', '"  "', "3"])
    def test_a_team_needs_a_name(self, problem, name):
        assert "name" in problem(team('["octo-ana"]', name))

    def test_a_team_with_its_name_left_out(self, problem):
        assert "name" in problem('[[teams]]\nmembers = ["octo-ana"]\n')

    @pytest.mark.parametrize("members", ['"octo-ana"', "[3]", '[""]', '["  "]', '["@octo-ana"]'])
    def test_members_must_be_logins(self, problem, members):
        message = problem(team(members))
        assert "Payments" in message and "logins" in message

    @pytest.mark.parametrize("value", ['"Payments"', '["octo-ana"]'])
    def test_primary_teams_must_be_a_table(self, problem, value):
        assert "primary_teams" in problem(f"primary_teams = {value}\n" + team('["octo-ana"]'))

    def test_a_setting_written_below_the_teams(self, problem):
        # TOML reads it as part of the last team, so the agent would be counted as a person.
        message = problem(team('["octo-ana"]') + ACCOUNTS)
        assert "agent_accounts" in message and "above" in message

    def test_a_setting_written_below_the_primary_teams(self, problem):
        message = problem(VALID + ACCOUNTS)
        assert "agent_accounts" in message and "above" in message


def run(tmp_path, monkeypatch, text):
    """Scan with this configuration: (exit code, client factory, report path)."""
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    config = tmp_path / "config.toml"
    config.write_text(text, encoding="utf-8")
    client = Mock()
    client.get_repo.return_value = mock_repo(load_recorded())
    factory = Mock(return_value=client)
    out = tmp_path / "out" / "report.md"
    code = cli.main(
        ["example-org/example-repo", "--config", str(config), "--report", str(out)],
        client_factory=factory,
        now=WINDOW_END,
    )
    return code, factory, out


class TestCommand:
    @pytest.mark.parametrize(
        "text, says",
        [
            (team("[]"), "no members"),
            (team('["octo-ana"]') + team('["octo-cy"]'), "two teams"),
            (NO_PRIMARY, "octo-ben"),
            (VALID + 'octo-ana = "Search"\n', "octo-ana"),
            (ACCOUNTS + team('["agent-example"]'), "agent-example"),
        ],
    )
    def test_an_invalid_roster_stops_the_scan(self, tmp_path, monkeypatch, capsys, text, says):
        code, factory, out = run(tmp_path, monkeypatch, text)
        assert code == 2
        factory.assert_not_called()
        assert not out.parent.exists()  # neither the report nor the records
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.startswith("Can't read the configuration: ")
        assert says in captured.err

    def test_a_valid_roster_reaches_the_report(self, tmp_path, monkeypatch):
        code, _, out = run(tmp_path, monkeypatch, VALID)
        assert code == 0
        assert TestReport.LINE in out.read_text(encoding="utf-8")

    def test_a_configuration_without_a_roster_reports_as_before(self, tmp_path, monkeypatch):
        code, _, out = run(tmp_path, monkeypatch, ACCOUNTS)
        assert code == 0
        assert TestReport.WITHOUT in out.read_text(encoding="utf-8")


class TestReport:
    LINE = "**Where the teams came from:** a roster the organization provided."
    WITHOUT = (
        "**Where the teams came from:** no team roster was provided and GitHub team membership "
        "wasn't read, so the whole repository is reported as one team."
    )

    @staticmethod
    def result(roster=None):
        pulls = prs(12, author="octo-ana")
        return assess(
            "example-org/example-repo", WINDOW, pulls, NO_CODEOWNERS, NO_LISTS, roster=roster
        )

    def test_the_same_work_on_one_team_has_the_same_levels(self, load):
        without = render(self.result())
        text = render(self.result(load(VALID)))
        assert without.count(self.WITHOUT) == 1 and self.LINE not in without
        assert text.count(self.LINE) == 1 and self.WITHOUT not in text
        row = next(line for line in without.splitlines() if line.startswith("| Whole repository |"))
        assert row.replace("Whole repository", "Payments") in text.splitlines()

    def test_pull_requests_go_to_the_rosters_teams(self, load):
        result = self.result(load(VALID))
        assert result.team_source is TeamSource.ROSTER
        assert [group.name for group in result.groups] == ["Payments"]
        assert result.groups[0].pr_count == 12

    def test_the_report_names_teams_but_not_members_with_no_part_in_the_work(self, load):
        text = render(self.result(load(VALID)))
        for name in ("Payments", "Search"):
            assert name in text
        for private in ("octo-ben", "octo-cy"):
            assert private not in text

    def test_report_design_has_the_same_line(self):
        design = (ROOT / "REPORT_DESIGN.md").read_text(encoding="utf-8")
        assert " ".join(design.replace("\n> ", "\n").split()).count(self.LINE) == 1
