"""v4: pull requests an agent app opened for a person (#107, decision 43).

GitHub marks a PR an app opened for a person with performed_via_github_app, on its issues list but
not on its pull request list. A listed agent app's mark is declared AI involvement (decision 8).
Any other app's isn't: release, stacked-PR and editor tools set it too. A PR whose app couldn't be
checked is never treated as checked.

The PR shapes below are as observed on December 23, 2026 (#107), with people's names replaced.
"""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock, patch

import pytest
from github import GithubException

from scanner.v4 import cli
from scanner.v4.assessment import assess
from scanner.v4.config import BUILTIN_AGENT_APPS, load_account_lists
from scanner.v4.detectors import agent_involvement, classify_account
from scanner.v4.github_source import fetch_opening_apps, with_opening_apps
from scanner.v4.models import AccountKind, Involvement
from scanner.v4.reporter import render
from tests.v4_helpers import (
    NO_CODEOWNERS,
    WINDOW,
    WINDOW_END,
    load_recorded,
    mock_issue,
    mock_repo,
    pr,
    prs,
)

BUILT_IN = load_account_lists(None)
INSIDE = WINDOW.start_date + timedelta(days=1)
BEFORE = WINDOW.start_date - timedelta(days=1)
APP = Involvement.AGENT_APP
TRAILER = Involvement.CO_AUTHOR_TRAILER


def kind(pull):
    return classify_account(pull.author, pull.author_is_bot, BUILT_IN)


def involvement(pull, lists=BUILT_IN):
    return agent_involvement(pull, kind(pull), lists.agent_apps)


def forbidden(status=403):
    return GithubException(status, {"message": "Not allowed"}, None)


# ---------------------------------------------------------------------------- the list of apps


class TestBuiltInApps:
    def test_the_five_agent_apps_observed(self):
        assert BUILTIN_AGENT_APPS == frozenset(
            {
                "copilot-swe-agent",
                "chatgpt-codex-connector",
                "cursor",
                "claude",
                "devin-ai-integration",
            }
        )

    def test_recognized_without_configuration(self):
        assert BUILT_IN.agent_apps == BUILTIN_AGENT_APPS
        assert BUILT_IN.configured_agent_apps == frozenset()

    @pytest.mark.parametrize(
        "slug", ["graphite-app", "github-codespaces", "claude-github-mcp-connector"]
    )
    def test_tools_and_connectors_are_not_agent_apps(self, slug):
        assert slug not in BUILTIN_AGENT_APPS

    def test_configured_apps_are_added_ignoring_case(self, tmp_path):
        path = tmp_path / "aints.toml"
        path.write_text('agent_apps = ["Acme-Agent"]\n')
        lists = load_account_lists(path)
        assert lists.agent_apps == BUILTIN_AGENT_APPS | {"acme-agent"}
        assert lists.configured_agent_apps == frozenset({"acme-agent"})

    def test_a_config_without_agent_apps_keeps_the_built_in_ones(self, tmp_path):
        path = tmp_path / "aints.toml"
        path.write_text('agent_accounts = ["agent-x"]\n')
        assert load_account_lists(path).agent_apps == BUILTIN_AGENT_APPS

    def test_agent_apps_must_be_a_list_of_names(self, tmp_path):
        path = tmp_path / "aints.toml"
        path.write_text('agent_apps = "acme-agent"\n')
        with pytest.raises(ValueError, match="agent_apps"):
            load_account_lists(path)


# ---------------------------------------------------------------------------- reading GitHub


class TestFetchOpeningApps:
    def repo(self, issues):
        repo = Mock()
        repo.get_issues.return_value = issues
        return repo

    def test_the_slug_or_none(self):
        repo = self.repo([mock_issue(12, INSIDE, "copilot-swe-agent"), mock_issue(11, INSIDE)])
        assert fetch_opening_apps(repo, WINDOW) == {12: "copilot-swe-agent", 11: ""}

    def test_asks_for_closed_items_updated_since_the_window_began(self):
        repo = self.repo([])
        fetch_opening_apps(repo, WINDOW)
        repo.get_issues.assert_called_once_with(
            state="closed", sort="updated", direction="desc", since=WINDOW.start_date
        )

    def test_stops_once_items_are_older_than_the_window(self):
        later = Mock()
        type(later).number = property(lambda _: pytest.fail("read past the window"))
        repo = self.repo([mock_issue(3, INSIDE), mock_issue(2, BEFORE), later])
        assert fetch_opening_apps(repo, WINDOW) == {3: ""}

    def test_with_issues_switched_off_the_list_still_holds_prs(self):
        # Observed on git/git (issues switched off), December 23, 2026: the list returned every
        # closed PR updated in the window, 77 of 77, with no app.
        repo = self.repo([mock_issue(n, INSIDE) for n in range(1, 78)])
        assert fetch_opening_apps(repo, WINDOW) == {n: "" for n in range(1, 78)}

    @pytest.mark.parametrize("status", [401, 403, 404, 410])
    def test_a_list_that_cant_be_read_is_none(self, status):
        repo = Mock()
        repo.get_issues.side_effect = forbidden(status)
        assert fetch_opening_apps(repo, WINDOW) is None

    def test_any_other_error_is_raised(self):
        repo = Mock()
        repo.get_issues.side_effect = forbidden(500)
        with pytest.raises(GithubException):
            fetch_opening_apps(repo, WINDOW)


class TestWithOpeningApps:
    def test_the_slug_none_or_couldnt_check(self):
        pulls = [pr(1), pr(2), pr(3)]
        found = with_opening_apps(pulls, {1: "cursor", 2: ""})
        assert [p.opened_by_app for p in found] == ["cursor", "", None]

    def test_a_list_that_couldnt_be_read_leaves_every_pr_unchecked(self):
        found = with_opening_apps([pr(1), pr(2)], None)
        assert [p.opened_by_app for p in found] == [None, None]

    def test_a_pr_built_without_it_has_no_app(self):
        assert pr(1).opened_by_app == ""


# The value a test PR carries before the command sets it: no real path produces it.
MARKER = "not-set-by-the-command"


class TestEveryScannedPrIsChecked:
    """However the list reads, every PR passed on from the command has an explicit value: a slug,
    "" (checked, no app) or None (couldn't check). Never the default a test PR is built with, so a
    real scan can't treat an unchecked PR as checked.
    """

    def scanned(self, monkeypatch, tmp_path, issues=(), issues_error=None):
        monkeypatch.setenv("GH_TOKEN", "agent-token")
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        repo = mock_repo(load_recorded(), issues_error=issues_error)
        if issues_error is None:
            repo.get_issues.return_value = list(issues)
        client = Mock()
        client.get_repo.return_value = repo
        fetched = [replace(pull, opened_by_app=MARKER) for pull in prs(3, start=101)]
        with (
            patch("scanner.v4.cli.fetch_merged_prs", return_value=fetched),
            patch("scanner.v4.cli.assess", wraps=assess) as assessed,
        ):
            code = cli.main(
                ["example-org/example-repo", "--report", str(tmp_path / "r.md")],
                client_factory=Mock(return_value=client),
                now=WINDOW_END,
            )
        assert code == 0
        return {p.number: p.opened_by_app for p in assessed.call_args.args[2]}

    def test_read_with_every_pr(self, monkeypatch, tmp_path):
        issues = [
            mock_issue(103, INSIDE),
            mock_issue(102, INSIDE, "copilot-swe-agent"),
            mock_issue(101, INSIDE),
        ]
        apps = self.scanned(monkeypatch, tmp_path, issues)
        assert apps == {101: "", 102: "copilot-swe-agent", 103: ""}

    def test_read_without_some_prs(self, monkeypatch, tmp_path):
        issues = [mock_issue(102, INSIDE, "copilot-swe-agent")]
        apps = self.scanned(monkeypatch, tmp_path, issues)
        assert apps == {101: None, 102: "copilot-swe-agent", 103: None}

    def test_list_refused(self, monkeypatch, tmp_path):
        apps = self.scanned(monkeypatch, tmp_path, issues_error=forbidden())
        assert apps == {101: None, 102: None, 103: None}


# ---------------------------------------------------------------------------- involvement


class TestInvolvement:
    def test_a_listed_app_is_declared_involvement(self):
        assert involvement(pr(1, opened_by_app="copilot-swe-agent")) == frozenset({APP})

    @pytest.mark.parametrize(
        "slug", ["graphite-app", "github-codespaces", "claude-github-mcp-connector", "dependabot"]
    )
    def test_any_other_app_isnt(self, slug):
        assert involvement(pr(1, opened_by_app=slug)) == frozenset()

    def test_no_app_isnt(self):
        assert involvement(pr(1, opened_by_app="")) == frozenset()

    def test_couldnt_check_isnt(self):
        assert involvement(pr(1, opened_by_app=None)) == frozenset()

    def test_a_configured_app_is(self, tmp_path):
        path = tmp_path / "aints.toml"
        path.write_text('agent_apps = ["acme-agent"]\n')
        lists = load_account_lists(path)
        assert involvement(pr(1, opened_by_app="Acme-Agent"), lists) == frozenset({APP})

    def test_without_the_list_of_apps_nothing_counts(self):
        pull = pr(1, opened_by_app="copilot-swe-agent")
        assert agent_involvement(pull, kind(pull)) == frozenset()

    def test_the_author_still_counts_as_a_person(self):
        assert kind(pr(1, author="alice", opened_by_app="copilot-swe-agent")) is AccountKind.PERSON


class TestRealShapes:
    """One PR from each built-in app, in the shape observed. Each was opened by the app for a
    person: the PR's author is the person (a User), and so is every commit's GitHub account.
    """

    def test_copilot_with_no_trailer(self):
        # Azure/awesome-azd#1160: one commit, by the person, with no trailer and no tool name.
        # Copilot was an assignee. Before #107, v4 didn't count it as agent-involved.
        pull = pr(
            1160,
            author="alice",
            messages=("Add a template to the gallery",),
            assignees=(("alice", False), ("Copilot", True)),
            opened_by_app="copilot-swe-agent",
        )
        assert involvement(replace(pull, opened_by_app="")) == frozenset()
        assert involvement(pull) == frozenset({APP})

    def test_codex_with_no_trailer(self):
        # `openai/openai-python#4527`: one commit by the person, no trailer. In the 8 Codex PRs
        # hand-checked, none had a trailer or a commit by a bot.
        pull = pr(
            4527, messages=("Fix a type in the client",), opened_by_app="chatgpt-codex-connector"
        )
        assert involvement(pull) == frozenset({APP})

    def test_cursor_crediting_only_a_person(self):
        # `huggingface/hub-docs#3180`: the agent's commit credits the person as co-author, which
        # isn't an AI trailer.
        pull = pr(
            3180,
            messages=(
                "Update the docs\n\nCo-authored-by: Alice <alice@users.noreply.github.com>",
                "Fix a link",
            ),
            opened_by_app="cursor",
        )
        assert involvement(pull) == frozenset({APP})

    def test_claude_with_its_trailer(self):
        # `getsentry/sentry#135635`: every commit carries Claude's trailer.
        pull = pr(
            135635,
            messages=(
                "Fix a flaky test\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>",
            ),
            opened_by_app="claude",
        )
        assert involvement(pull) == frozenset({APP, TRAILER})

    def test_devin_with_a_trailer_v4_doesnt_recognize(self):
        # `calcom/companion#246`: Devin's trailer names its bot account, which the trailer
        # detector doesn't recognize, so only the app declares it.
        devin = (
            "Co-Authored-By: Devin AI "
            "<158243242+devin-ai-integration[bot]@users.noreply.github.com>"
        )
        pull = pr(
            246, messages=(f"Add a setting\n\n{devin}",), opened_by_app="devin-ai-integration"
        )
        assert involvement(pull) == frozenset({APP})


# ---------------------------------------------------------------------------- the assessment


def run(pulls, lists=BUILT_IN):
    return assess("example-org/example-repo", WINDOW, pulls, NO_CODEOWNERS, lists)


class TestAssessment:
    def test_counted_as_agent_involved(self):
        pulls = prs(5, opened_by_app="copilot-swe-agent") + prs(5, start=10)
        result = run(pulls)
        assert result.agent_involved_pr_count == 5
        group = result.groups[0]
        assert group.agent_involved_count == 5
        assert group.involvement_counts == {"agent_app": 5}

    def test_enough_for_the_dimension(self):
        pulls = prs(5, opened_by_app="chatgpt-codex-connector") + prs(5, start=10)
        assert run(pulls).groups[0].delegation_unknown is False

    def test_counts_how_many_prs_people_authored_couldnt_be_checked(self):
        pulls = prs(3, opened_by_app=None) + prs(7, start=10)
        result = run(pulls)
        assert (result.apps_unchecked, result.person_pr_count) == (3, 10)

    def test_prs_from_agent_accounts_and_bots_need_no_check(self):
        pulls = (
            prs(2, author="Copilot", is_bot=True, opened_by_app=None)
            + prs(2, start=10, author="dependabot[bot]", is_bot=True, opened_by_app=None)
            + prs(8, start=20)
        )
        result = run(pulls)
        assert (result.apps_unchecked, result.person_pr_count) == (0, 8)

    def test_the_cant_see_list_says_how_many_couldnt_be_checked(self):
        pulls = prs(12, opened_by_app=None) + prs(28, start=100)
        line = next(item for item in run(pulls).cant_see if "agent app" in item)
        assert line.startswith(
            "Whether an agent app opened 12 of the 40 pull requests people authored"
        )

    def test_nothing_in_the_cant_see_list_when_every_pr_was_checked(self):
        assert not any("agent app" in item for item in run(prs(10)).cant_see)


# ---------------------------------------------------------------------------- the report


def who_was_counted(text):
    return text.split("<summary>Who was counted</summary>")[1].split("</details>")[0]


class TestReport:
    def test_lists_the_built_in_apps_by_slug(self):
        part = who_was_counted(render(run(prs(10))))
        assert (
            "- Agent apps: `chatgpt-codex-connector`, `claude`, `copilot-swe-agent`, `cursor` and "
            "`devin-ai-integration` (built in)"
        ) in part

    def test_lists_configured_apps_first(self, tmp_path):
        path = tmp_path / "aints.toml"
        path.write_text('agent_apps = ["acme-agent"]\n')
        part = who_was_counted(render(run(prs(10), load_account_lists(path))))
        assert (
            "- Agent apps: `acme-agent` (from the configuration); `chatgpt-codex-connector`" in part
        )

    def test_the_involvement_line(self):
        pulls = prs(5, opened_by_app="copilot-swe-agent") + prs(5, start=10)
        part = who_was_counted(render(run(pulls)))
        assert (
            "How AI involvement was declared: 5 pull requests were opened by an agent app for a "
            "person (a pull request can count more than once)."
        ) in part

    def test_one_opened_by_an_app(self):
        pulls = prs(1, opened_by_app="cursor") + prs(9, start=10)
        assert "1 pull request was opened by an agent app for a person" in who_was_counted(
            render(run(pulls))
        )

    def test_with_an_agent_account_each_part_reads_on_its_own(self):
        pulls = (
            prs(1, opened_by_app="cursor")
            + prs(2, start=10, author="Copilot", is_bot=True)
            + prs(7, start=20)
        )
        assert (
            "How AI involvement was declared: 1 pull request was opened by an agent app for a "
            "person and 2 pull requests came from an agent account"
        ) in who_was_counted(render(run(pulls)))

    @pytest.mark.parametrize(
        "unchecked,total,sentence",
        [
            (
                12,
                40,
                "Aints couldn't check whether an agent app opened 12 of the 40 pull requests "
                "people authored, so any it did open aren't counted here.",
            ),
            (
                1,
                40,
                "Aints couldn't check whether an agent app opened 1 of the 40 pull requests "
                "people authored, so if it did, it isn't counted here.",
            ),
            (
                40,
                40,
                "Aints couldn't check whether an agent app opened any of the 40 pull requests "
                "people authored, so any it did open aren't counted here.",
            ),
        ],
    )
    def test_says_how_many_couldnt_be_checked(self, unchecked, total, sentence):
        pulls = prs(unchecked, opened_by_app=None) + prs(total - unchecked, start=100)
        assert sentence in who_was_counted(render(run(pulls)))

    def test_the_only_pr_people_authored(self):
        pulls = prs(1, opened_by_app=None) + prs(9, start=10, author="Copilot", is_bot=True)
        assert (
            "Aints couldn't check whether an agent app opened the 1 pull request people "
            "authored, so if it did, it isn't counted here."
        ) in who_was_counted(render(run(pulls)))

    def test_nothing_said_when_every_pr_was_checked(self):
        assert "couldn't check whether an agent app" not in render(run(prs(10)))

    def test_signal_1s_observation_names_the_app_as_a_way_of_declaring(self):
        """Now checks that app-opened PRs have left signal 1's "People also opened" sentence."""
        pulls = (
            prs(5, author="Copilot", is_bot=True, reviews=())
            + prs(3, start=10, opened_by_app="copilot-swe-agent", reviews=())
            + prs(2, start=20)
        )
        text = render(run(pulls))
        assert "People also opened" not in text
        assert (
            "An agent app also opened 3 pull requests for the person who asked for the work, but "
            "they can't count here"
        ) in text
