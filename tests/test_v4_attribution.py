"""v4: each merged PR counts toward a team through a person (#87, decisions 38 and 39)."""

from dataclasses import fields
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest

from scanner.v4 import cli
from scanner.v4.assessment import assess
from scanner.v4.github_source import fetch_merged_prs
from scanner.v4.models import AccountLists, NotOnRoster, Roster, TeamSource
from scanner.v4.record import build_records
from scanner.v4.reporter import render
from scanner.v4.thresholds import NO_PERSON_QUESTION
from tests.v4_helpers import (
    MERGED_AT,
    NO_CODEOWNERS,
    WINDOW,
    WINDOW_END,
    codeowners,
    load_recorded,
    mock_repo,
    pr,
    prs,
    review,
)

LISTS = AccountLists(
    agent_accounts=frozenset({"agent-example", "copilot"}),
    machine_accounts=frozenset({"release-robot"}),
    configured_agent_accounts=frozenset({"agent-example"}),
)
# octo-ben is on both teams; load_roster keeps only the primary one, Search.
ROSTER = Roster(
    teams=("Payments", "Search"),
    team_of={"octo-ana": "Payments", "octo-ben": "Search", "octo-cy": "Search"},
)


def run(pulls, roster=ROSTER, source=NO_CODEOWNERS):
    return assess("example-org/example-repo", WINDOW, pulls, source, LISTS, roster=roster)


def by_team(result):
    return {group.name: group.pr_numbers for group in result.groups}


def trailer(login, email=None):
    email = email or f"1234+{login}@users.noreply.github.com"
    return f"Fix a bug\n\nCo-authored-by: Someone <{email}>"


def agent_pr(number=1, people=(), assigned=(), approved=(), **kwargs):
    """An agent account's PR, with the people each way of finding a person names."""
    return pr(
        number,
        author="agent-example",
        messages=tuple(trailer(login) for login in people) or ("Fix a bug",),
        assignees=tuple((login, False) for login in assigned),
        reviews=tuple(review(login) for login in approved),
        **kwargs,
    )


def team_of(pull):
    """The one team a PR counted toward, or None."""
    teams = by_team(run([pull]))
    assert len(teams) <= 1
    return next(iter(teams), None)


class TestPeoplesPullRequests:
    def test_a_persons_pr_goes_to_their_team(self):
        result = run([pr(1, author="octo-ana"), pr(2, author="octo-cy")])
        assert by_team(result) == {"Payments": [1], "Search": [2]}
        assert result.team_source is TeamSource.ROSTER

    def test_logins_ignore_case(self):
        assert team_of(pr(1, author="Octo-Ana")) == "Payments"

    def test_the_primary_team_wins(self):
        assert team_of(pr(1, author="octo-ben")) == "Search"

    def test_the_author_decides_whatever_else_the_pr_names(self):
        pull = pr(
            1,
            author="octo-ana",
            messages=(trailer("octo-cy"), "Fix\n\nCo-authored-by: Claude <noreply@anthropic.com>"),
            assignees=(("octo-cy", False),),
            reviews=(review("octo-cy"),),
        )
        assert team_of(pull) == "Payments"

    def test_every_counted_pr_lands_in_one_place(self):
        pulls = [
            pr(1, author="octo-ana"),
            pr(2, author="octo-cy"),
            pr(3, author="octo-dee"),
            agent_pr(4),
            agent_pr(5, approved=["octo-ana"]),
            pr(6, author="release-robot"),
        ]
        result = run(pulls)
        placed = sum(by_team(result).values(), [])
        placed += result.not_on_roster.pr_numbers + result.not_on_roster.no_person
        assert sorted(placed) == [1, 2, 3, 4, 5]  # the release bot stays out of every count
        assert result.merged_pr_count == 5


class TestAgentPullRequests:
    def test_a_co_author_decides_first(self):
        pull = agent_pr(people=["octo-ana"], assigned=["octo-cy"], approved=["octo-cy"])
        assert team_of(pull) == "Payments"

    def test_then_the_assignee(self):
        assert team_of(agent_pr(assigned=["octo-ana"], approved=["octo-cy"])) == "Payments"

    def test_then_the_approval(self):
        assert team_of(agent_pr(approved=["octo-ana"])) == "Payments"

    def test_the_latest_approval_decides(self):
        early = review("octo-cy", submitted_at=MERGED_AT - timedelta(days=2))
        pull = pr(1, author="agent-example", reviews=(review("octo-ana"), early))
        assert team_of(pull) == "Payments"

    def test_the_first_person_decides_even_off_the_roster(self):
        result = run([agent_pr(people=["octo-dee"], assigned=["octo-ana"], approved=["octo-ana"])])
        assert by_team(result) == {}
        assert result.not_on_roster.logins == ("octo-dee",)

    @pytest.mark.parametrize("named", [["octo-ana", "octo-cy"], ["octo-ana", "octo-dee"]])
    def test_a_way_naming_people_on_different_teams_moves_on(self, named):
        assert team_of(agent_pr(people=named, approved=["octo-cy"])) == "Search"
        assert team_of(agent_pr(assigned=named, approved=["octo-cy"])) == "Search"

    def test_a_way_naming_several_people_on_one_team_decides(self):
        pull = agent_pr(people=["octo-ben", "octo-cy"], approved=["octo-ana"])
        assert team_of(pull) == "Search"

    @pytest.mark.parametrize(
        "line",
        [
            "Co-authored-by: Claude <noreply@anthropic.com>",
            "Co-authored-by: Claude <81847+claude@users.noreply.github.com>",
            "Co-authored-by: Agent <1+agent-example@users.noreply.github.com>",
            "Co-authored-by: Robot <1+release-robot@users.noreply.github.com>",
            "Co-authored-by: App <1+some-app[bot]@users.noreply.github.com>",
            "Co-authored-by: Ghost <1+ghost@users.noreply.github.com>",
            "Co-authored-by: Cy <octo-cy@example.com>",  # no login in it: never guessed
            "Thanks to <1+octo-cy@users.noreply.github.com>",  # not a trailer
        ],
    )
    def test_co_authors_that_dont_name_a_person(self, line):
        pull = pr(
            1,
            author="agent-example",
            messages=(f"Fix a bug\n\n{line}",),
            reviews=(review("octo-ana"),),
        )
        assert team_of(pull) == "Payments"

    @pytest.mark.parametrize(
        "line",
        [
            "Co-authored-by: Ana <octo-ana@users.noreply.github.com>",
            "co-authored-by: Ana <1+Octo-Ana@users.noreply.github.com>",
            "Co-Authored-By: Ana <1+octo-ana@users.noreply.github.com>\r",
        ],
    )
    def test_ways_a_co_author_can_be_written(self, line):
        assert team_of(pr(1, author="agent-example", messages=(f"Fix\n\n{line}",))) == "Payments"

    def test_assignees_that_arent_people(self):
        assigned = (
            ("agent-example", False),
            ("Copilot", True),
            ("release-robot", False),
            ("ghost", False),
        )
        pull = pr(1, author="agent-example", assignees=assigned, reviews=(review("octo-ana"),))
        assert team_of(pull) == "Payments"

    @pytest.mark.parametrize(
        "one",
        [
            review("octo-ana", submitted_at=MERGED_AT + timedelta(hours=1)),
            review("octo-ana", state="COMMENTED"),
            review("helper[bot]", is_bot=True),
            review("ghost"),
        ],
    )
    def test_reviews_that_dont_name_an_approver(self, one):
        result = run([pr(1, author="agent-example", reviews=(one,))])
        assert by_team(result) == {}
        assert result.not_on_roster.no_person == [1]


class TestNotOnTheRoster:
    PULLS = [
        *prs(10, author="octo-ana"),
        *prs(4, start=20, author="octo-dee"),
        *prs(3, start=30, author="octo-eli"),
        agent_pr(40, title="Add search"),
        pr(41, author="agent-example", reviews_unread=True),
    ]
    LINE = (
        "**Not on the roster:** 7 merged pull requests whose person isn't on the roster, and 2 "
        "agent pull requests where no person could be found."
    )

    @staticmethod
    def section(text):
        return text.split("\n## Not on the roster\n")[1].split("\n## ")[0]

    def test_the_two_kinds_are_kept_apart(self):
        group = run(self.PULLS).not_on_roster
        assert group.pr_numbers == [20, 21, 22, 23, 30, 31, 32]
        assert group.logins == ("octo-dee", "octo-eli")
        assert group.no_person == [40, 41]
        assert group.reviews_unread == 1

    def test_one_line_under_the_table_gives_both_counts(self):
        glance = render(run(self.PULLS)).split("## At a glance")[1].split("\n## ")[0]
        assert self.LINE in glance

    def test_the_section_says_who_to_add(self):
        section = self.section(render(run(self.PULLS)))
        assert "7 merged pull requests" in section
        assert "`octo-dee`, `octo-eli`" in section
        assert "octo-ana" not in section

    def test_the_section_lists_agent_prs_with_no_person_and_asks(self):
        section = self.section(render(run(self.PULLS)))
        assert "#40 (Add search), #41" in section
        assert f"💬 {NO_PERSON_QUESTION}" in section
        assert "Reviews couldn't be read on 1 of them" in section

    def test_only_one_kind(self):
        people = self.section(render(run([pr(1, author="octo-dee")])))
        assert NO_PERSON_QUESTION not in people
        agents = self.section(render(run([agent_pr(1)])))
        assert "add these logins" not in agents
        assert "Reviews couldn't be read" not in agents

    def test_a_login_is_listed_once_whatever_its_case(self):
        result = run([pr(1, author="octo-dee"), pr(2, author="Octo-Dee")])
        assert [login.lower() for login in result.not_on_roster.logins] == ["octo-dee"]

    def test_a_deleted_account_isnt_a_login_to_add(self):
        result = run([pr(1, author="ghost"), pr(2, author="octo-dee")])
        assert result.not_on_roster.pr_numbers == [1, 2]
        assert result.not_on_roster.logins == ("octo-dee",)
        section = self.section(render(result))
        assert "ghost" not in section
        assert "deleted account" in section

    def test_only_a_deleted_account(self):
        section = self.section(render(run([pr(1, author="ghost")])))
        assert "add these logins" not in section
        assert "deleted account" in section

    def test_no_level_finding_or_record(self):
        result = run(self.PULLS)
        assert list(by_team(result)) == ["Payments"]
        assert not any("roster" in finding.title.lower() for finding in result.findings)
        assert [name for name, _ in build_records(result, WINDOW_END)] == ["payments.toml"]

    def test_nothing_is_said_when_everyone_is_on_it(self):
        text = render(run(prs(10, author="octo-ana")))
        assert "Not on the roster" not in text


class TestNoFigurePerPerson:
    def test_the_group_holds_no_count_for_a_login(self):
        assert {field.name for field in fields(NotOnRoster)} == {
            "pr_numbers",
            "logins",
            "deleted",
            "no_person",
            "reviews_unread",
        }
        group = run(TestNotOnTheRoster.PULLS).not_on_roster
        assert all(isinstance(login, str) for login in group.logins)

    def test_the_section_gives_only_the_total(self):
        section = TestNotOnTheRoster.section(render(run(TestNotOnTheRoster.PULLS)))
        assert "4 " not in section and "3 " not in section  # octo-dee's and octo-eli's own counts

    def test_changing_who_did_how_much_changes_nothing(self):
        """The same total, split differently between the same people, reads the same."""
        first = prs(4, author="octo-dee") + prs(3, start=5, author="octo-eli")
        second = prs(1, author="octo-dee") + prs(6, start=2, author="octo-eli")
        assert render(run(first)) == render(run(second))

    def test_nor_within_a_team(self):
        first = prs(9, author="octo-ben") + prs(3, start=10, author="octo-cy")
        second = prs(2, author="octo-ben") + prs(10, start=3, author="octo-cy")
        assert render(run(first)) == render(run(second))


class TestTeamsInTheReport:
    def test_the_opening_line_says_a_roster(self):
        text = render(run(prs(10, author="octo-ana")))
        opening = text.split("\n## ")[0]
        assert "**Where the teams came from:** a roster the organization provided." in opening

    def test_quiet_teams_share_one_line(self):
        text = render(run(prs(10, author="octo-ana")))
        assert text.count("Search") == 1
        assert "On the roster, with no merged pull requests here: Search." in text
        assert "| Payments |" in text

    def test_no_line_when_every_team_has_prs(self):
        text = render(run([pr(1, author="octo-ana"), pr(2, author="octo-cy")]))
        assert "with no merged pull requests here" not in text

    @pytest.mark.parametrize("pulls", [[], prs(3, author="octo-dee")])
    def test_no_team_has_any(self, pulls):
        text = render(run(pulls))
        assert "No team on the roster has merged pull requests here" in text
        assert "| Team |" not in text
        assert "with no merged pull requests here: Payments and Search." in text
        assert "No areas changed" not in text

    def test_a_name_with_markdown_in_it_is_shown_as_typed(self):
        roster = Roster(teams=("Pay | Ops",), team_of={"octo-ana": "Pay | Ops"})
        result = run(prs(10, author="octo-ana"), roster)
        assert "| Pay \\| Ops |" in render(result)
        assert 'team = "Pay | Ops"' in build_records(result, WINDOW_END)[0][1]

    def test_areas_come_from_codeowners_for_each_team(self):
        source = codeowners("/pay/ @example-org/anyone\n/find/ @example-org/someone\n")
        pulls = prs(10, author="octo-ana", files=("pay/a.py",))
        pulls += prs(10, start=20, author="octo-cy", files=("find/a.py", "other/b.py"))
        result = run(pulls, source=source)
        areas = {g.name: [(a.area, a.owners) for a in g.areas] for g in result.groups}
        assert areas == {
            "Payments": [("/pay/", ("@example-org/anyone",))],
            "Search": [("/find/", ("@example-org/someone",)), ("other/", ())],
        }

    def test_the_unowned_files_finding_still_covers_the_repository(self):
        source = codeowners("/pay/ @example-org/anyone\n")
        pulls = prs(10, author="octo-ana", files=("pay/a.py",))
        pulls += prs(10, start=20, author="octo-dee", files=("other/b.py",))
        text = render(run(pulls, source=source))
        assert "1 of 2 files changed in the window match no CODEOWNERS rule" in text


class TestWithoutARoster:
    def test_the_whole_repository(self):
        result = run(TestNotOnTheRoster.PULLS, roster=None)
        assert list(by_team(result)) == ["Whole repository"]
        assert result.team_source is TeamSource.WHOLE_REPOSITORY
        assert result.not_on_roster is None and result.quiet_teams == ()
        text = render(result)
        assert "Not on the roster" not in text and "On the roster" not in text


class TestDocs:
    @staticmethod
    def flat(name):
        text = (Path(__file__).parent.parent / name).read_text(encoding="utf-8")
        return " ".join(text.replace("\n> ", "\n").replace("\n>\n", "\n\n").split())

    def test_report_design_shows_the_section_and_lines_as_rendered(self):
        text = render(run(TestNotOnTheRoster.PULLS))
        design = self.flat("REPORT_DESIGN.md")
        assert " ".join(TestNotOnTheRoster.section(text).split()) in design
        assert TestNotOnTheRoster.LINE in design
        assert "On the roster, with no merged pull requests here: Search." in design

    def test_the_question_is_in_signals(self):
        assert NO_PERSON_QUESTION in self.flat("SIGNALS.md")


class TestFromGitHub:
    def test_assignees_are_read(self):
        recorded = load_recorded()
        recorded["pulls"][0]["assignees"] = [
            {"login": "octo-ana", "type": "User"},
            {"login": "Copilot", "type": "Bot"},
        ]
        pulls = fetch_merged_prs(mock_repo(recorded), WINDOW)
        number = recorded["pulls"][0]["number"]
        found = next(p for p in pulls if p.number == number)
        assert found.assignees == (("octo-ana", False), ("Copilot", True))
        assert all(p.assignees == () for p in pulls if p.number != number)

    def test_the_command_counts_an_assigned_agent_pr_for_the_team(self, tmp_path, monkeypatch):
        recorded = load_recorded()
        recorded["pulls"][0]["user"] = {"login": "agent-example", "type": "User"}
        recorded["pulls"][0]["assignees"] = [{"login": "octo-ana", "type": "User"}]
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        config = tmp_path / "config.toml"
        config.write_text(
            'agent_accounts = ["agent-example"]\n'
            '[[teams]]\nname = "Payments"\nmembers = ["octo-ana"]\n',
            encoding="utf-8",
        )
        client = Mock()
        client.get_repo.return_value = mock_repo(recorded)
        out = tmp_path / "report.md"
        code = cli.main(
            ["example-org/example-repo", "--config", str(config), "--report", str(out)],
            client_factory=Mock(return_value=client),
            now=WINDOW_END,
        )
        assert code == 0
        text = out.read_text(encoding="utf-8")
        assert "| Payments | Not enough data |" in text
        assert "## Not on the roster" in text
        assert [p.name for p in (tmp_path / "report-records").iterdir()] == ["payments.toml"]
